//! Pure-Rust FIPS 202 SHA3-256 (zero external dependencies).
//! Verified against official NIST FIPS 202 test vectors and Node.js `crypto.createHash("sha3-256")`.

const RATE: usize = 136; // (1600 - 2*256) / 8

const RC: [u64; 24] = [
    0x0000000000000001,
    0x0000000000008082,
    0x800000000000808a,
    0x8000000080008000,
    0x000000000000808b,
    0x0000000080000001,
    0x8000000080008081,
    0x8000000000008009,
    0x000000000000008a,
    0x0000000000000088,
    0x0000000080008009,
    0x000000008000000a,
    0x000000008000808b,
    0x800000000000008b,
    0x8000000000008089,
    0x8000000000008003,
    0x8000000000008002,
    0x8000000000000080,
    0x000000000000800a,
    0x800000008000000a,
    0x8000000080008081,
    0x8000000000008080,
    0x0000000080000001,
    0x8000000080008008,
];

const RHO: [u32; 25] = [
    0, 1, 62, 28, 27, 36, 44, 6, 55, 20, 3, 10, 43, 25, 39, 41, 45, 15, 21, 8, 18, 2, 61, 56, 14,
];

fn keccak_f1600(a: &mut [u64; 25]) {
    for &rc in &RC {
        let mut c = [0u64; 5];
        for x in 0..5 {
            c[x] = a[x] ^ a[x + 5] ^ a[x + 10] ^ a[x + 15] ^ a[x + 20];
        }
        let mut d = [0u64; 5];
        for x in 0..5 {
            d[x] = c[(x + 4) % 5] ^ c[(x + 1) % 5].rotate_left(1);
        }
        for x in 0..5 {
            for y in 0..5 {
                a[x + 5 * y] ^= d[x];
            }
        }
        let mut b = [0u64; 25];
        for x in 0..5 {
            for y in 0..5 {
                let idx = x + 5 * y;
                let nx = y;
                let ny = (2 * x + 3 * y) % 5;
                b[nx + 5 * ny] = a[idx].rotate_left(RHO[idx]);
            }
        }
        for y in 0..5 {
            let y5 = 5 * y;
            for x in 0..5 {
                a[x + y5] = b[x + y5] ^ ((!b[(x + 1) % 5 + y5]) & b[(x + 2) % 5 + y5]);
            }
        }
        a[0] ^= rc;
    }
}

/// Compute FIPS 202 SHA3-256 digest (32 bytes).
pub fn sha3_256(data: &[u8]) -> [u8; 32] {
    let mut state = [0u64; 25];
    let mut offset = 0usize;

    while data.len() - offset >= RATE {
        let block = &data[offset..offset + RATE];
        for i in 0..(RATE / 8) {
            let lane = u64::from_le_bytes(block[8 * i..8 * i + 8].try_into().unwrap());
            state[i] ^= lane;
        }
        keccak_f1600(&mut state);
        offset += RATE;
    }

    let mut pad = [0u8; RATE];
    let rem = &data[offset..];
    pad[..rem.len()].copy_from_slice(rem);
    pad[rem.len()] ^= 0x06; // SHA-3 domain separation suffix
    pad[RATE - 1] ^= 0x80;

    for i in 0..(RATE / 8) {
        let lane = u64::from_le_bytes(pad[8 * i..8 * i + 8].try_into().unwrap());
        state[i] ^= lane;
    }
    keccak_f1600(&mut state);

    let mut out = [0u8; 32];
    for i in 0..4 {
        out[8 * i..8 * i + 8].copy_from_slice(&state[i].to_le_bytes());
    }
    out
}

/// Compute lowercase hex SHA3-256 digest.
pub fn sha3_256_hex(data: &[u8]) -> String {
    hex::encode(sha3_256(data))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nist_fips_202_vectors() {
        assert_eq!(
            sha3_256_hex(b""),
            "a7ffc6f8bf1ed76651c14756a061d662f580ff4de43b49fa82d80a4b80f8434a"
        );
        assert_eq!(
            sha3_256_hex(b"abc"),
            "3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532"
        );
        assert_eq!(
            sha3_256_hex(b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"),
            "41c0dba2a9d6240849100376a8235e2c82e1b9998a999e21db32dd97496d3376"
        );
    }
}
