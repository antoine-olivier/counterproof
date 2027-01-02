# Counterproof V2 — Minimal Hermetic Audit Image (Linux)
# Includes: bubblewrap (`bwrap`), fuse-overlayfs, elan + Lean 4.36.0, nanoda_bin, counterproof.

FROM rust:1.88-slim AS builder

WORKDIR /build
COPY Cargo.toml Cargo.lock ./
COPY src ./src
RUN cargo build --release --locked

# Optional external kernel builder (`nanoda_bin`)
FROM rust:1.88-slim AS nanoda-builder
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
ARG NANODA_REPO="https://github.com/ammkrn/nanoda_lib.git"
ARG NANODA_REV="main"
RUN git init /nanoda \
    && cd /nanoda \
    && git remote add origin "$NANODA_REPO" \
    && git fetch --depth 1 origin "$NANODA_REV" \
    && git checkout FETCH_HEAD \
    && git rev-parse HEAD > /nanoda.rev \
    && cargo build --release --bin nanoda_bin

FROM debian:bookworm-slim AS runtime

RUN apt-get update && apt-get install -y --no-install-recommends \
        bubblewrap \
        ca-certificates \
        curl \
        fuse-overlayfs \
        git \
        libgmp10 \
    && rm -rf /var/lib/apt/lists/*

ENV ELAN_HOME=/opt/elan \
    PATH="/opt/elan/bin:/usr/local/bin:/usr/bin:/bin"

# Install pinned Lean 4 toolchain (>= 4.32.2 safe baseline; v4.36.0)
ARG LEAN_TOOLCHAIN="leanprover/lean4:v4.36.0"
RUN curl -sSf https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh \
    | sh -s -- -y --no-modify-path --default-toolchain "$LEAN_TOOLCHAIN" \
    && chmod -R a+rX /opt/elan

COPY --from=builder /build/target/release/counterproof /usr/local/bin/counterproof
COPY --from=nanoda-builder /nanoda/target/release/nanoda_bin /usr/local/bin/nanoda_bin
COPY --from=nanoda-builder /nanoda.rev /opt/counterproof/nanoda.rev
COPY lean/CpExtract.lean /opt/counterproof/lean/CpExtract.lean
COPY sandbox/run_sandbox.sh /usr/local/bin/counterproof-sandbox
COPY sandbox/schema.sql /opt/counterproof/sandbox/schema.sql

RUN chmod 755 /usr/local/bin/counterproof /usr/local/bin/nanoda_bin /usr/local/bin/counterproof-sandbox \
    && mkdir -p /store/mathlib /work /out \
    && useradd -m -u 10001 counterproof \
    && chown -R counterproof:counterproof /work /out

USER counterproof
WORKDIR /work

ENTRYPOINT ["/usr/local/bin/counterproof-sandbox"]
