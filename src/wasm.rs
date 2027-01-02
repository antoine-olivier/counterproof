//! Unified WebAssembly C-ABI exports for Counterproof V2:
//! - Lean 4 static scanner (`cp_scan_lean_json`)
//! - Module B Statcheck + GRIM/GRIMMER (`cp_scan_stats_json`, `cp_grimmer_json`)
//! - DSSE in-toto Ed25519 receipt verifier (`cp_verify_receipt_json`)

use crate::policy::PolicyProfile;
use crate::receipt::{DsseEnvelope, VerifyRequirements, verify_receipt};
use crate::scan::scan_lean_memory;
use crate::stats::{SdFormula, audit_text, check_grim, check_grimmer};
use serde::Serialize;
use std::alloc::{Layout, alloc, dealloc};
use std::slice;
use std::sync::atomic::{AtomicUsize, Ordering};

static LAST_LEN: AtomicUsize = AtomicUsize::new(0);

#[unsafe(no_mangle)]
pub extern "C" fn cp_alloc(len: usize) -> *mut u8 {
    if len == 0 {
        return std::ptr::null_mut();
    }
    let layout = Layout::from_size_align(len, 1).expect("valid layout");
    unsafe { alloc(layout) }
}

#[unsafe(no_mangle)]
pub extern "C" fn cp_free(ptr: *mut u8, len: usize) {
    if ptr.is_null() || len == 0 {
        return;
    }
    let layout = Layout::from_size_align(len, 1).expect("valid layout");
    unsafe { dealloc(ptr, layout) }
}

#[unsafe(no_mangle)]
pub extern "C" fn cp_result_len() -> usize {
    LAST_LEN.load(Ordering::Relaxed)
}

fn return_json<T: Serialize>(val: &T) -> *mut u8 {
    let s = serde_json::to_string(val).unwrap_or_else(|e| format!("{{\"error\":\"{e}\"}}"));
    let bytes = s.into_bytes();
    let len = bytes.len();
    LAST_LEN.store(len, Ordering::Relaxed);
    let ptr = cp_alloc(len);
    if !ptr.is_null() {
        unsafe {
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), ptr, len);
        }
    }
    ptr
}

fn read_utf8<'a>(ptr: *const u8, len: usize) -> &'a str {
    if ptr.is_null() || len == 0 {
        return "";
    }
    let slice = unsafe { slice::from_raw_parts(ptr, len) };
    std::str::from_utf8(slice).unwrap_or("")
}

#[derive(Serialize)]
struct WasmStatsOut {
    summary: crate::stats::StatsAuditSummary,
    report: crate::scan::ScanReport,
}

#[unsafe(no_mangle)]
pub extern "C" fn cp_scan_stats_json(ptr: *const u8, len: usize, alpha: f64) -> *mut u8 {
    let text = read_utf8(ptr, len);
    let a = if alpha > 0.0 && alpha < 1.0 {
        alpha
    } else {
        0.05
    };
    let (summary, report) = audit_text("browser-input", text, a, PolicyProfile::Strict);
    return_json(&WasmStatsOut { summary, report })
}

#[derive(Serialize)]
struct WasmGrimmerOut {
    n: u32,
    mean: f64,
    sd: f64,
    grim: crate::stats::GrimStatus,
    grimmer: crate::stats::GrimmerStatus,
}

#[unsafe(no_mangle)]
pub extern "C" fn cp_grimmer_json(
    n: u32,
    mean: f64,
    mean_dec: u32,
    sd: f64,
    sd_dec: u32,
    sample_formula: u32,
) -> *mut u8 {
    let grim = check_grim(n as u64, mean, mean_dec);
    let formula = if sample_formula == 0 {
        SdFormula::Population
    } else {
        SdFormula::Sample
    };
    let grimmer = check_grimmer(n as u64, mean, mean_dec, sd, sd_dec, formula);
    return_json(&WasmGrimmerOut {
        n,
        mean,
        sd,
        grim,
        grimmer,
    })
}

#[unsafe(no_mangle)]
pub extern "C" fn cp_scan_lean_json(ptr: *const u8, len: usize) -> *mut u8 {
    let src = read_utf8(ptr, len);
    let report = scan_lean_memory("input.lean", src, PolicyProfile::Strict);
    return_json(&report)
}

#[unsafe(no_mangle)]
pub extern "C" fn cp_verify_receipt_json(
    receipt_ptr: *const u8,
    receipt_len: usize,
    pub_hex_ptr: *const u8,
    pub_hex_len: usize,
) -> *mut u8 {
    let receipt_str = read_utf8(receipt_ptr, receipt_len);
    let pub_hex = read_utf8(pub_hex_ptr, pub_hex_len).trim();
    let Ok(pub_bytes) = hex::decode(pub_hex) else {
        return return_json(&serde_json::json!({ "verified": false, "error": "invalid pub_key hex" }));
    };
    let Ok(env) = serde_json::from_str::<DsseEnvelope>(receipt_str) else {
        return return_json(&serde_json::json!({ "verified": false, "error": "invalid DSSE JSON" }));
    };
    let vr = verify_receipt(&env, &pub_bytes, &VerifyRequirements::default());
    return_json(&vr)
}
