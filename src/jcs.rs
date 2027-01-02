use serde_json::Value;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum JcsError {
    #[error("non-finite JSON number is forbidden by RFC 8785")]
    NonFiniteNumber,
    #[error(
        "floating-point JSON numbers (including integer-valued floats such as 1.0) are not supported; only JSON integers (i64/u64) are accepted"
    )]
    UnsupportedFloat,
    #[error("JSON serialization failed: {0}")]
    Serialization(String),
}

/// Serialize a `serde_json::Value` into canonical JSON per RFC 8785 (JCS):
/// - Object keys sorted by UTF-16 code unit order (RFC 8785 §3.2.3).
/// - No insignificant whitespace.
/// - Minimal string escaping per RFC 8785 §3.2.2.2.
/// - Accepts ONLY JSON integers (`i64`/`u64`) and rejects all JSON floating-point
///   numbers (including finite integer-valued floats such as `1.0`) as well as
///   non-finite numbers (fail-closed).
pub fn to_canonical_string(value: &Value) -> Result<String, JcsError> {
    let mut out = String::new();
    write_canonical(value, &mut out)?;
    Ok(out)
}

fn write_canonical(value: &Value, out: &mut String) -> Result<(), JcsError> {
    match value {
        Value::Null => out.push_str("null"),
        Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                out.push_str(&i.to_string());
            } else if let Some(u) = n.as_u64() {
                out.push_str(&u.to_string());
            } else if let Some(f) = n.as_f64() {
                if !f.is_finite() {
                    return Err(JcsError::NonFiniteNumber);
                }
                return Err(JcsError::UnsupportedFloat);
            } else {
                return Err(JcsError::NonFiniteNumber);
            }
        }
        Value::String(s) => write_json_string(s, out),
        Value::Array(items) => {
            out.push('[');
            for (idx, item) in items.iter().enumerate() {
                if idx > 0 {
                    out.push(',');
                }
                write_canonical(item, out)?;
            }
            out.push(']');
        }
        Value::Object(map) => {
            let mut entries: Vec<(&String, &Value)> = map.iter().collect();
            entries.sort_by(|(a, _), (b, _)| cmp_utf16(a, b));
            out.push('{');
            for (idx, (k, v)) in entries.iter().enumerate() {
                if idx > 0 {
                    out.push(',');
                }
                write_json_string(k, out);
                out.push(':');
                write_canonical(v, out)?;
            }
            out.push('}');
        }
    }
    Ok(())
}

fn write_json_string(s: &str, out: &mut String) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\u{08}' => out.push_str("\\b"),
            '\u{0C}' => out.push_str("\\f"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                out.push_str(&format!("\\u{:04x}", c as u32));
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

/// Compare two strings by their UTF-16 code unit sequence (RFC 8785 §3.2.3).
fn cmp_utf16(a: &str, b: &str) -> std::cmp::Ordering {
    let mut ia = a.encode_utf16();
    let mut ib = b.encode_utf16();
    loop {
        match (ia.next(), ib.next()) {
            (Some(ua), Some(ub)) if ua != ub => return ua.cmp(&ub),
            (Some(_), Some(_)) => continue,
            (Some(_), None) => return std::cmp::Ordering::Greater,
            (None, Some(_)) => return std::cmp::Ordering::Less,
            (None, None) => return std::cmp::Ordering::Equal,
        }
    }
}
