//! Module B — Deterministic statistical consistency verifier (Statcheck + GRIM/GRIMMER + Tables)
//! integrated with Counterproof V2's 4-dimension trust policy (`CP008`) and DSSE Ed25519 receipts.
//!
//! Hard invariant (C2): statistical consistency alone stays at `CoverageLevel::StaticOnly`
//! (`TrustTier::Indeterminate` when clean, `TrustTier::T4IncompleteOrVacuous` on proven
//! arithmetic decision/granularity/table-sum defects).

use crate::policy::{
    CoverageLevel, ExecutionStatus, PolicyProfile, SemanticStatus, SignalClass, classify_signal,
    evaluate_policy,
};
use crate::scan::{DeclarationInventory, Finding, ImportGraph, ScanReport, Severity};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::f64::consts::PI;

// ---------------------------------------------------------------------------
// 1. Exact special functions & p-values (pure Rust f64)
// ---------------------------------------------------------------------------

const EPS: f64 = 1.0e-14;
const FPMIN: f64 = 1.0e-300;
const MAX_ITERS: usize = 500;

pub fn ln_gamma(z: f64) -> f64 {
    const COEFFS: [f64; 9] = [
        0.999_999_999_999_809_9,
        676.520_368_121_885_1,
        -1_259.139_216_722_402_8,
        771.323_428_777_653_1,
        -176.615_029_162_140_6,
        12.507_343_278_686_905,
        -0.138_571_095_265_720_12,
        9.984_369_578_019_572e-6,
        1.505_632_735_149_311_6e-7,
    ];
    if z < 0.5 {
        PI.ln() - (PI * z).sin().ln() - ln_gamma(1.0 - z)
    } else {
        let z1 = z - 1.0;
        let mut x = COEFFS[0];
        for (i, &c) in COEFFS.iter().enumerate().skip(1) {
            x += c / (z1 + i as f64);
        }
        let t = z1 + 7.5;
        0.5 * (2.0 * PI).ln() + (z1 + 0.5) * t.ln() - t + x.ln()
    }
}

fn betacf(a: f64, b: f64, x: f64) -> f64 {
    let qab = a + b;
    let qap = a + 1.0;
    let qam = a - 1.0;
    let mut c = 1.0;
    let mut d = 1.0 - qab * x / qap;
    if d.abs() < FPMIN {
        d = FPMIN;
    }
    d = 1.0 / d;
    let mut h = d;
    for m in 1..=MAX_ITERS {
        let mf = m as f64;
        let m2 = 2.0 * mf;
        let aa = mf * (b - mf) * x / ((qam + m2) * (a + m2));
        d = 1.0 + aa * d;
        if d.abs() < FPMIN {
            d = FPMIN;
        }
        c = 1.0 + aa / c;
        if c.abs() < FPMIN {
            c = FPMIN;
        }
        d = 1.0 / d;
        h *= d * c;

        let aa = -(a + mf) * (qab + mf) * x / ((a + m2) * (qap + m2));
        d = 1.0 + aa * d;
        if d.abs() < FPMIN {
            d = FPMIN;
        }
        c = 1.0 + aa / c;
        if c.abs() < FPMIN {
            c = FPMIN;
        }
        d = 1.0 / d;
        let del = d * c;
        h *= del;
        if (del - 1.0).abs() < EPS {
            break;
        }
    }
    h
}

pub fn regularized_incomplete_beta(a: f64, b: f64, x: f64) -> f64 {
    if x <= 0.0 {
        return 0.0;
    }
    if x >= 1.0 {
        return 1.0;
    }
    let bt = (ln_gamma(a + b) - ln_gamma(a) - ln_gamma(b) + a * x.ln() + b * (1.0 - x).ln()).exp();
    if x < (a + 1.0) / (a + b + 2.0) {
        bt * betacf(a, b, x) / a
    } else {
        1.0 - bt * betacf(b, a, 1.0 - x) / b
    }
}

pub fn regularized_gamma_q(a: f64, x: f64) -> f64 {
    if x <= 0.0 {
        return 1.0;
    }
    if a <= 0.0 {
        return f64::NAN;
    }
    let gln = ln_gamma(a);
    if x < a + 1.0 {
        let mut ap = a;
        let mut sum = 1.0 / a;
        let mut del = sum;
        for _ in 0..MAX_ITERS {
            ap += 1.0;
            del *= x / ap;
            sum += del;
            if del.abs() < sum.abs() * EPS {
                break;
            }
        }
        let p = sum * (-x + a * x.ln() - gln).exp();
        (1.0 - p).clamp(0.0, 1.0)
    } else {
        let mut b = x + 1.0 - a;
        let mut c = 1.0 / FPMIN;
        let mut d = 1.0 / b;
        let mut h = d;
        for i in 1..=MAX_ITERS {
            let fi = i as f64;
            let an = -fi * (fi - a);
            b += 2.0;
            d = an * d + b;
            if d.abs() < FPMIN {
                d = FPMIN;
            }
            c = b + an / c;
            if c.abs() < FPMIN {
                c = FPMIN;
            }
            d = 1.0 / d;
            let del = d * c;
            h *= del;
            if (del - 1.0).abs() < EPS {
                break;
            }
        }
        ((-x + a * x.ln() - gln).exp() * h).clamp(0.0, 1.0)
    }
}

pub fn p_value_t(t_val: f64, df: f64) -> Option<f64> {
    if !t_val.is_finite() || !df.is_finite() || df <= 0.0 {
        return None;
    }
    let x = df / (df + t_val * t_val);
    Some(regularized_incomplete_beta(df * 0.5, 0.5, x).clamp(0.0, 1.0))
}

pub fn p_value_f(f_val: f64, df1: f64, df2: f64) -> Option<f64> {
    if !f_val.is_finite()
        || !df1.is_finite()
        || !df2.is_finite()
        || df1 <= 0.0
        || df2 <= 0.0
        || f_val < 0.0
    {
        return None;
    }
    if f_val == 0.0 {
        return Some(1.0);
    }
    let x = df2 / (df2 + df1 * f_val);
    Some(regularized_incomplete_beta(df2 * 0.5, df1 * 0.5, x).clamp(0.0, 1.0))
}

pub fn p_value_chi2(chi2_val: f64, df: f64) -> Option<f64> {
    if !chi2_val.is_finite() || !df.is_finite() || df <= 0.0 || chi2_val < 0.0 {
        return None;
    }
    Some(regularized_gamma_q(df * 0.5, chi2_val * 0.5))
}

pub fn p_value_r(r_val: f64, df: f64) -> Option<f64> {
    if !r_val.is_finite() || !df.is_finite() || df <= 0.0 || r_val.abs() > 1.0 {
        return None;
    }
    if r_val.abs() == 1.0 {
        return Some(0.0);
    }
    let t_val = r_val * (df / (1.0 - r_val * r_val)).sqrt();
    p_value_t(t_val, df)
}

pub fn p_value_z(z_val: f64) -> Option<f64> {
    if !z_val.is_finite() {
        return None;
    }
    Some(regularized_gamma_q(0.5, 0.5 * z_val * z_val))
}

// ---------------------------------------------------------------------------
// 2. Statcheck extractor & interval evaluator
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TestKind {
    T,
    F,
    Chi2,
    R,
    Z,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PComparator {
    Equal,
    Less,
    LessOrEqual,
    Greater,
    GreaterOrEqual,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum StatVerdict {
    Consistent,
    OneTailedCandidate,
    Inconsistent,
    DecisionError,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExtractedStat {
    pub kind: TestKind,
    pub df1: Option<f64>,
    pub df2: Option<f64>,
    pub stat_value: f64,
    pub stat_decimals: u32,
    pub p_comp: PComparator,
    pub reported_p: f64,
    pub p_decimals: u32,
    pub byte_offset: usize,
    pub raw_snippet: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct StatCheckResult {
    pub extracted: ExtractedStat,
    pub computed_p: f64,
    pub computed_p_min: f64,
    pub computed_p_max: f64,
    pub verdict: StatVerdict,
}

pub fn evaluate_stat(stat: ExtractedStat, alpha: f64) -> Option<StatCheckResult> {
    let compute = |v: f64| -> Option<f64> {
        match stat.kind {
            TestKind::T => p_value_t(v, stat.df1?),
            TestKind::F => p_value_f(v, stat.df1?, stat.df2?),
            TestKind::Chi2 => p_value_chi2(v, stat.df1?),
            TestKind::R => p_value_r(v, stat.df1?),
            TestKind::Z => p_value_z(v),
        }
    };

    let computed_p = compute(stat.stat_value)?;
    let half_stat = 0.5 * 10_f64.powi(-(stat.stat_decimals as i32));
    let (v_lo, v_hi) = match stat.kind {
        TestKind::F | TestKind::Chi2 => (
            (stat.stat_value - half_stat).max(0.0),
            stat.stat_value + half_stat,
        ),
        TestKind::R => (
            (stat.stat_value - half_stat).clamp(-1.0, 1.0),
            (stat.stat_value + half_stat).clamp(-1.0, 1.0),
        ),
        TestKind::T | TestKind::Z => (stat.stat_value - half_stat, stat.stat_value + half_stat),
    };

    let p_a = compute(v_lo).unwrap_or(computed_p);
    let p_b = compute(v_hi).unwrap_or(computed_p);
    let crosses_zero =
        matches!(stat.kind, TestKind::T | TestKind::R | TestKind::Z) && v_lo <= 0.0 && v_hi >= 0.0;
    let computed_p_min = p_a.min(p_b).min(computed_p);
    let computed_p_max = if crosses_zero {
        1.0
    } else {
        p_a.max(p_b).max(computed_p)
    };

    let half_p = 0.5 * 10_f64.powi(-(stat.p_decimals as i32));
    let eps = 1.0e-12;

    let is_compatible = |p_lo: f64, p_hi: f64| -> bool {
        match stat.p_comp {
            PComparator::Equal => {
                let rep_lo = (stat.reported_p - half_p).max(0.0) - eps;
                let rep_hi = (stat.reported_p + half_p).min(1.0) + eps;
                p_lo <= rep_hi && p_hi >= rep_lo
            }
            PComparator::Less => p_lo < stat.reported_p + eps,
            PComparator::LessOrEqual => p_lo <= stat.reported_p + eps,
            PComparator::Greater => p_hi > stat.reported_p - eps,
            PComparator::GreaterOrEqual => p_hi >= stat.reported_p - eps,
        }
    };

    let verdict = if is_compatible(computed_p_min, computed_p_max) {
        StatVerdict::Consistent
    } else if matches!(stat.kind, TestKind::T | TestKind::R | TestKind::Z)
        && is_compatible(computed_p_min * 0.5, computed_p_max * 0.5)
    {
        StatVerdict::OneTailedCandidate
    } else {
        let reported_sig = match stat.p_comp {
            PComparator::Equal => stat.reported_p < alpha,
            PComparator::Less | PComparator::LessOrEqual => stat.reported_p <= alpha,
            PComparator::Greater | PComparator::GreaterOrEqual => false,
        };
        let computed_sig = if reported_sig {
            computed_p_min < alpha
        } else {
            computed_p_max < alpha
        };
        if reported_sig != computed_sig {
            StatVerdict::DecisionError
        } else {
            StatVerdict::Inconsistent
        }
    };

    Some(StatCheckResult {
        extracted: stat,
        computed_p,
        computed_p_min,
        computed_p_max,
        verdict,
    })
}

pub fn scan_text(text: &str, alpha: f64) -> Vec<StatCheckResult> {
    extract_stats(text)
        .into_iter()
        .filter_map(|s| evaluate_stat(s, alpha))
        .collect()
}

pub fn extract_stats(text: &str) -> Vec<ExtractedStat> {
    let mut results = Vec::new();
    let bytes = text.as_bytes();
    let mut i = 0;

    while i < bytes.len() {
        let prev_is_alnum =
            i > 0 && (bytes[i - 1].is_ascii_alphanumeric() || bytes[i - 1] == b'_');
        if !prev_is_alnum
            && let Some((stat, end_idx)) = try_parse_at(text, i)
        {
            results.push(stat);
            i = end_idx;
            continue;
        }
        let ch_len = text[i..].chars().next().map_or(1, char::len_utf8);
        i += ch_len;
    }

    results
}

fn try_parse_at(text: &str, start: usize) -> Option<(ExtractedStat, usize)> {
    let rest = &text[start..];
    let (kind, mut pos) = if rest.starts_with("chi2") || rest.starts_with("Chi2") {
        (TestKind::Chi2, start + 4)
    } else if rest.starts_with("\\chi^2") {
        (TestKind::Chi2, start + "\\chi^2".len())
    } else if rest.starts_with("\\chi^{2}") {
        (TestKind::Chi2, start + "\\chi^{2}".len())
    } else if rest.starts_with("χ²") {
        (TestKind::Chi2, start + "χ²".len())
    } else if rest.starts_with("χ2") {
        (TestKind::Chi2, start + "χ2".len())
    } else if rest.starts_with("X²") || rest.starts_with("x²") {
        (TestKind::Chi2, start + "X²".len())
    } else if rest.starts_with("X2") || rest.starts_with("x2") {
        (TestKind::Chi2, start + 2)
    } else if rest.starts_with('t') || rest.starts_with('T') {
        (TestKind::T, start + 1)
    } else if rest.starts_with('F') {
        (TestKind::F, start + 1)
    } else if rest.starts_with('r') || rest.starts_with('R') {
        (TestKind::R, start + 1)
    } else if rest.starts_with('z') || rest.starts_with('Z') {
        (TestKind::Z, start + 1)
    } else {
        return None;
    };

    pos = skip_ws(text, pos);

    let (mut df1, mut df2) = match kind {
        TestKind::Z => (None, None),
        TestKind::F => {
            if text[pos..].starts_with('(') {
                pos = expect_char(text, pos, '(')?;
                let (d1, _, p1) = parse_number(text, skip_ws(text, pos))?;
                pos = skip_ws(text, p1);
                pos = expect_char(text, pos, ',')?;
                let (d2, _, p2) = parse_number(text, skip_ws(text, pos))?;
                pos = skip_ws(text, p2);
                pos = expect_char(text, pos, ')')?;
                (Some(d1), Some(d2))
            } else {
                return None;
            }
        }
        TestKind::T | TestKind::Chi2 | TestKind::R => {
            if text[pos..].starts_with('(') {
                pos = expect_char(text, pos, '(')?;
                let (d1, _, p1) = parse_number(text, skip_ws(text, pos))?;
                pos = skip_ws(text, p1);
                if kind == TestKind::Chi2 && text[pos..].starts_with(',') {
                    let close_rel = text[pos..].find(')')?;
                    pos = pos + close_rel + 1;
                } else {
                    pos = expect_char(text, pos, ')')?;
                }
                (Some(d1), None)
            } else {
                (None, None)
            }
        }
    };

    pos = skip_ws(text, pos);
    pos = expect_char(text, pos, '=')?;
    pos = skip_ws(text, pos);

    let (stat_value, stat_decimals, p_after_val) = parse_number(text, pos)?;
    pos = skip_ws_and_dollar(text, p_after_val);

    if text[pos..].starts_with(',')
        || text[pos..].starts_with(';')
        || text[pos..].starts_with('(')
    {
        pos += 1;
    } else {
        return None;
    }
    pos = skip_ws_and_dollar(text, pos);

    if df1.is_none() && matches!(kind, TestKind::T | TestKind::Chi2 | TestKind::R) {
        if text[pos..].starts_with("df") || text[pos..].starts_with("DF") {
            pos = skip_ws_and_dollar(text, pos + 2);
            pos = expect_char(text, pos, '=')?;
            let (d1, _, p_after_df) = parse_number(text, skip_ws_and_dollar(text, pos))?;
            df1 = Some(d1);
            pos = skip_ws_and_dollar(text, p_after_df);
            if text[pos..].starts_with(',') || text[pos..].starts_with(';') {
                pos += 1;
                pos = skip_ws_and_dollar(text, pos);
            } else {
                return None;
            }
        } else if kind == TestKind::R
            && (text[pos..].starts_with('N') || text[pos..].starts_with('n'))
        {
            pos = skip_ws_and_dollar(text, pos + 1);
            pos = expect_char(text, pos, '=')?;
            let (n_val, _, p_after_n) = parse_number(text, skip_ws_and_dollar(text, pos))?;
            if n_val <= 2.0 {
                return None;
            }
            df1 = Some(n_val - 2.0);
            pos = skip_ws_and_dollar(text, p_after_n);
            if text[pos..].starts_with(',') || text[pos..].starts_with(';') {
                pos += 1;
                pos = skip_ws_and_dollar(text, pos);
            } else {
                return None;
            }
        } else {
            return None;
        }
    }

    if text[pos..].starts_with('p') || text[pos..].starts_with('P') {
        pos += 1;
    } else {
        return None;
    }
    pos = skip_ws_and_dollar(text, pos);

    let (p_comp, p_after_comp) = parse_comparator(text, pos)?;
    pos = skip_ws_and_dollar(text, p_after_comp);

    let (reported_p, p_decimals, end_pos) = parse_number(text, pos)?;
    if !(0.0..=1.0).contains(&reported_p) {
        return None;
    }

    if kind != TestKind::F {
        df2 = None;
    }

    Some((
        ExtractedStat {
            kind,
            df1,
            df2,
            stat_value,
            stat_decimals,
            p_comp,
            reported_p,
            p_decimals,
            byte_offset: start,
            raw_snippet: text[start..end_pos].to_string(),
        },
        end_pos,
    ))
}

fn skip_ws(text: &str, mut pos: usize) -> usize {
    while let Some(ch) = text[pos..].chars().next() {
        if ch.is_whitespace() {
            pos += ch.len_utf8();
        } else {
            break;
        }
    }
    pos
}

fn skip_ws_and_dollar(text: &str, mut pos: usize) -> usize {
    while let Some(ch) = text[pos..].chars().next() {
        if ch.is_whitespace() || ch == '$' {
            pos += ch.len_utf8();
        } else {
            break;
        }
    }
    pos
}

fn expect_char(text: &str, pos: usize, expected: char) -> Option<usize> {
    let ch = text[pos..].chars().next()?;
    if ch == expected {
        Some(pos + ch.len_utf8())
    } else {
        None
    }
}

fn parse_comparator(text: &str, pos: usize) -> Option<(PComparator, usize)> {
    let rest = &text[pos..];
    if rest.starts_with("<=") {
        Some((PComparator::LessOrEqual, pos + 2))
    } else if rest.starts_with(">=") {
        Some((PComparator::GreaterOrEqual, pos + 2))
    } else if rest.starts_with('≤') {
        Some((PComparator::LessOrEqual, pos + '≤'.len_utf8()))
    } else if rest.starts_with('≥') {
        Some((PComparator::GreaterOrEqual, pos + '≥'.len_utf8()))
    } else if rest.starts_with('=') {
        Some((PComparator::Equal, pos + 1))
    } else if rest.starts_with('<') {
        Some((PComparator::Less, pos + 1))
    } else if rest.starts_with('>') {
        Some((PComparator::Greater, pos + 1))
    } else {
        None
    }
}

fn parse_number(text: &str, start: usize) -> Option<(f64, u32, usize)> {
    let mut pos = start;
    let mut negative = false;

    if let Some(ch) = text[pos..].chars().next() {
        if ch == '-' || ch == '−' || ch == '–' {
            negative = true;
            pos += ch.len_utf8();
        } else if ch == '+' {
            pos += 1;
        }
    }

    let num_start = pos;
    let mut saw_digit = false;
    let mut saw_dot = false;
    let mut decimals: u32 = 0;

    while let Some(ch) = text[pos..].chars().next() {
        if ch.is_ascii_digit() {
            saw_digit = true;
            if saw_dot {
                decimals += 1;
            }
            pos += 1;
        } else if ch == '.' && !saw_dot {
            saw_dot = true;
            pos += 1;
        } else {
            break;
        }
    }

    if !saw_digit {
        return None;
    }

    let mantissa: f64 = text[num_start..pos].parse().ok()?;
    let mut exp: i32 = 0;

    if let Some(ch) = text[pos..].chars().next() {
        if ch == 'e' || ch == 'E' {
            if let Some((e_val, new_pos)) = parse_signed_int(text, pos + 1) {
                exp = e_val;
                pos = new_pos;
            }
        } else {
            let ws_pos = skip_ws(text, pos);
            let after_times = if text[ws_pos..].starts_with("\\times") {
                Some(ws_pos + "\\times".len())
            } else if text[ws_pos..].starts_with('×') {
                Some(ws_pos + '×'.len_utf8())
            } else if text[ws_pos..].starts_with('x') || text[ws_pos..].starts_with('X') {
                Some(ws_pos + 1)
            } else {
                None
            };
            if let Some(tpos) = after_times {
                let p10 = skip_ws(text, tpos);
                if text[p10..].starts_with("10") {
                    let p_hat = skip_ws(text, p10 + 2);
                    if text[p_hat..].starts_with('^') {
                        let mut p_exp = skip_ws(text, p_hat + 1);
                        let braced = text[p_exp..].starts_with('{');
                        if braced {
                            p_exp = skip_ws(text, p_exp + 1);
                        }
                        if let Some((e_val, mut end_exp)) = parse_signed_int(text, p_exp) {
                            if braced {
                                end_exp = skip_ws(text, end_exp);
                                if text[end_exp..].starts_with('}') {
                                    exp = e_val;
                                    pos = end_exp + 1;
                                }
                            } else {
                                exp = e_val;
                                pos = end_exp;
                            }
                        }
                    }
                }
            }
        }
    }

    let mut val = mantissa * 10_f64.powi(exp);
    if negative {
        val = -val;
    }
    let eff_decimals = if exp < 0 {
        decimals.saturating_add((-exp) as u32)
    } else {
        decimals
    };

    Some((val, eff_decimals, pos))
}

fn parse_signed_int(text: &str, start: usize) -> Option<(i32, usize)> {
    let mut pos = start;
    let mut neg = false;
    if let Some(sign) = text[pos..].chars().next() {
        if sign == '-' || sign == '−' || sign == '–' {
            neg = true;
            pos += sign.len_utf8();
        } else if sign == '+' {
            pos += 1;
        }
    }
    let dig_start = pos;
    while let Some(d) = text[pos..].chars().next() {
        if d.is_ascii_digit() {
            pos += 1;
        } else {
            break;
        }
    }
    if pos == dig_start {
        return None;
    }
    let val: i32 = text[dig_start..pos].parse().ok()?;
    Some((if neg { -val } else { val }, pos))
}

// ---------------------------------------------------------------------------
// 3. GRIM & GRIMMER (Allard 2018 exact parity + integrality)
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum GrimStatus {
    Consistent,
    Inconsistent,
    NotApplicable,
    InvalidInput,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SdFormula {
    Sample,
    Population,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum GrimmerStatus {
    Consistent,
    MeanInconsistent,
    SdInconsistent,
    InvalidInput,
}

pub fn check_grim(n: u64, reported_mean: f64, decimals: u32) -> GrimStatus {
    if n == 0 || !reported_mean.is_finite() || decimals > 6 {
        return GrimStatus::InvalidInput;
    }
    if n >= 10_u64.pow(decimals) {
        return GrimStatus::NotApplicable;
    }
    let (min_sum, max_sum) = compatible_integer_sums(n, reported_mean, decimals);
    if min_sum <= max_sum {
        GrimStatus::Consistent
    } else {
        GrimStatus::Inconsistent
    }
}

pub fn check_grimmer(
    n: u64,
    reported_mean: f64,
    mean_decimals: u32,
    reported_sd: f64,
    sd_decimals: u32,
    formula: SdFormula,
) -> GrimmerStatus {
    if n < 2
        || !reported_mean.is_finite()
        || !reported_sd.is_finite()
        || reported_sd < 0.0
        || mean_decimals > 6
        || sd_decimals > 6
    {
        return GrimmerStatus::InvalidInput;
    }

    let (min_sum, max_sum) = compatible_integer_sums(n, reported_mean, mean_decimals);
    if min_sum > max_sum {
        return GrimmerStatus::MeanInconsistent;
    }

    let half_sd = 0.5 / (10_u64.pow(sd_decimals) as f64);
    let tol = 1.0e-9;
    let sd_lo = (reported_sd - half_sd - tol).max(0.0);
    let sd_hi = reported_sd + half_sd + tol;
    let var_lo = sd_lo * sd_lo;
    let var_hi = sd_hi * sd_hi;

    let nf = n as f64;
    let denom = match formula {
        SdFormula::Sample => (n - 1) as f64,
        SdFormula::Population => nf,
    };

    for s in min_sum..=max_sum {
        let sf = s as f64;
        let mean_sq_term = (sf * sf) / nf;
        let q_lo = denom * var_lo + mean_sq_term - tol;
        let q_hi = denom * var_hi + mean_sq_term + tol;

        let q_min_int = min_integer_sum_of_squares(s, n);
        let start_q = (q_lo.ceil() as i128).max(q_min_int);
        let end_q = q_hi.floor() as i128;

        if start_q <= end_q {
            let s_parity = (s as i128).rem_euclid(2);
            let first_matching = if start_q.rem_euclid(2) == s_parity {
                start_q
            } else {
                start_q + 1
            };
            if first_matching <= end_q {
                return GrimmerStatus::Consistent;
            }
        }
    }

    GrimmerStatus::SdInconsistent
}

fn compatible_integer_sums(n: u64, reported_mean: f64, decimals: u32) -> (i64, i64) {
    let scale_f = 10_u64.pow(decimals) as f64;
    let nf = n as f64;
    let half_step = 0.5 / scale_f;
    let tol = 1.0e-9;
    let min_sum = ((reported_mean - half_step - tol) * nf).ceil() as i64;
    let max_sum = ((reported_mean + half_step + tol) * nf).floor() as i64;
    (min_sum, max_sum)
}

fn min_integer_sum_of_squares(s: i64, n: u64) -> i128 {
    let s128 = s as i128;
    let n128 = n as i128;
    let q = s128.div_euclid(n128);
    let r = s128.rem_euclid(n128);
    (n128 - r) * q * q + r * (q + 1) * (q + 1)
}

// ---------------------------------------------------------------------------
// 4. Deterministic table checks (percent sums, counts, duplicate rows)
// ---------------------------------------------------------------------------

pub fn check_percent_sum_consistent(entries: &[(f64, u32)], target: f64) -> bool {
    let mut sum = 0.0;
    let mut tol = 0.0;
    for &(val, dec) in entries {
        sum += val;
        tol += 0.5 * 10_f64.powi(-(dec as i32));
    }
    (sum - target).abs() <= tol + 1.0e-9
}

pub fn check_count_sum_consistent(counts: &[i64], reported_total: i64) -> bool {
    counts.iter().copied().sum::<i64>() == reported_total
}

pub fn find_duplicate_rows(rows: &[Vec<String>], min_cells: usize) -> Vec<Vec<usize>> {
    let mut seen: BTreeMap<Vec<String>, Vec<usize>> = BTreeMap::new();
    for (idx, row) in rows.iter().enumerate() {
        if row.len() < min_cells {
            continue;
        }
        let norm: Vec<String> = row.iter().map(|c| c.trim().to_string()).collect();
        if norm.iter().all(String::is_empty) {
            continue;
        }
        seen.entry(norm).or_default().push(idx);
    }
    seen.into_values().filter(|v| v.len() > 1).collect()
}

// ---------------------------------------------------------------------------
// 5. Bridge to Counterproof V2 4D Policy, SARIF & DSSE Receipts (`CP008`)
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StatsAuditSummary {
    pub tests_extracted: usize,
    pub consistent: usize,
    pub one_tailed: usize,
    pub inconsistent: usize,
    pub decision_errors: usize,
    pub results: Vec<StatCheckResult>,
}

/// Audit a scientific text under Counterproof V2's 4D policy and produce a `ScanReport`
/// ready for `sarif::build_sarif` and `receipt::build_statement` / `sign_statement`.
pub fn audit_text(
    source_name: &str,
    text: &str,
    alpha: f64,
    profile: PolicyProfile,
) -> (StatsAuditSummary, ScanReport) {
    let mut hasher = Sha256::new();
    hasher.update(text.as_bytes());
    let sources_sha256 = hex::encode(hasher.finalize());

    let results = scan_text(text, alpha);
    let mut findings = Vec::new();
    let mut signals: Vec<(SignalClass, String)> = Vec::new();

    let mut consistent = 0usize;
    let mut one_tailed = 0usize;
    let mut inconsistent = 0usize;
    let mut decision_errors = 0usize;

    for r in &results {
        let (line, column) = line_col_from_offset(text, r.extracted.byte_offset);
        match r.verdict {
            StatVerdict::Consistent => consistent += 1,
            StatVerdict::OneTailedCandidate => {
                one_tailed += 1;
                let code = "STAT_ONE_TAILED_CANDIDATE";
                let class = classify_signal("CP008", code, profile);
                signals.push((class, format!("CP008:{code}")));
                findings.push(Finding {
                    rule_id: "CP008".to_string(),
                    code: code.to_string(),
                    severity: Severity::Note,
                    file: source_name.to_string(),
                    line,
                    column,
                    message: format!(
                        "One-tailed candidate: `{}` (two-tailed p={:.5}, reported p={})",
                        r.extracted.raw_snippet, r.computed_p, r.extracted.reported_p
                    ),
                });
            }
            StatVerdict::Inconsistent => {
                inconsistent += 1;
                let code = "STAT_INCONSISTENT";
                let class = classify_signal("CP008", code, profile);
                signals.push((class, format!("CP008:{code}")));
                findings.push(Finding {
                    rule_id: "CP008".to_string(),
                    code: code.to_string(),
                    severity: Severity::Warning,
                    file: source_name.to_string(),
                    line,
                    column,
                    message: format!(
                        "Arithmetic p-value inconsistency: `{}` (computed p={:.5} in [{:.5}, {:.5}], reported p={})",
                        r.extracted.raw_snippet,
                        r.computed_p,
                        r.computed_p_min,
                        r.computed_p_max,
                        r.extracted.reported_p
                    ),
                });
            }
            StatVerdict::DecisionError => {
                decision_errors += 1;
                let code = "STAT_DECISION_ERROR";
                let class = classify_signal("CP008", code, profile);
                signals.push((class, format!("CP008:{code}")));
                findings.push(Finding {
                    rule_id: "CP008".to_string(),
                    code: code.to_string(),
                    severity: Severity::Error,
                    file: source_name.to_string(),
                    line,
                    column,
                    message: format!(
                        "Decision error at alpha={alpha}: `{}` (computed p={:.5} in [{:.5}, {:.5}], reported p={})",
                        r.extracted.raw_snippet,
                        r.computed_p,
                        r.computed_p_min,
                        r.computed_p_max,
                        r.extracted.reported_p
                    ),
                });
            }
        }
    }

    let verdict = evaluate_policy(
        ExecutionStatus::Complete,
        CoverageLevel::StaticOnly,
        SemanticStatus::Unknown,
        profile,
        &signals,
        vec!["statcheck_p_recompute".to_string()],
        vec!["raw_data_replay".to_string(), "formal_kernel".to_string()],
    );

    let report = ScanReport {
        root: source_name.to_string(),
        policy_profile: profile,
        lean_toolchain: None,
        lean_toolchain_sha256: None,
        sources_sha256,
        files_scanned: 1,
        declarations: DeclarationInventory::default(),
        imports: ImportGraph::default(),
        findings,
        verdict,
    };

    let summary = StatsAuditSummary {
        tests_extracted: results.len(),
        consistent,
        one_tailed,
        inconsistent,
        decision_errors,
        results,
    };

    (summary, report)
}

fn line_col_from_offset(text: &str, byte_offset: usize) -> (usize, usize) {
    let clamped = byte_offset.min(text.len());
    let prefix = &text[..clamped];
    let line = prefix.bytes().filter(|&b| b == b'\n').count() + 1;
    let col = prefix
        .rfind('\n')
        .map_or(prefix.chars().count() + 1, |idx| {
            prefix[idx + 1..].chars().count() + 1
        });
    (line, col)
}
