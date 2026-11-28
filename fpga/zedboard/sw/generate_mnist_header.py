"""Generate C header with verified trained MNIST MLP & CNN weights, pre-packed NPU B buffers,
and 100 validation images/labels from p3/04_trained_workloads/artifacts."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ART  = ROOT / "p3/04_trained_workloads/artifacts"
OUT  = Path(__file__).resolve().parent / "mnist_trained_data.h"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_artifacts():
    for line in (ART / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        exp, name = line.split("  ", 1)
        got = sha256(ART / name)
        if got != exp:
            raise RuntimeError(f"SHA256 mismatch on {name}: {got} != {exp}")


def pack_b_matrix(w_kn, k_dim: int, n_dim: int) -> bytes:
    """Pack logical B[K][N] (row-major k*N + n) into NPU ABI 1.0 B layout:
    For m_tile = 0 (B is identical per m_tile; for M>8 we tile or pass M<=8/replicate per m_tile),
    here for 1 m_tile: (n_tile * Q + chunk) * 512 + kk * 8 + lane."""
    nt = (n_dim + 7) // 8
    q  = (k_dim + 63) // 64
    buf = bytearray(nt * q * 512)
    for nj in range(nt):
        for c in range(q):
            base = (nj * q + c) * 512
            for kk in range(64):
                gk = c * 64 + kk
                if gk < k_dim:
                    off = base + kk * 8
                    for lane in range(8):
                        gn = nj * 8 + lane
                        if gn < n_dim:
                            buf[off + lane] = w_kn[gk * n_dim + gn] & 0xFF
    return bytes(buf)


def fmt_i8(arr, name: str, align: int = 8) -> str:
    lines = [f"static const int8_t {name}[{len(arr)}] __attribute__((aligned({align}))) = {{"]
    for i in range(0, len(arr), 24):
        chunk = ", ".join(str(((v + 128) % 256) - 128) for v in arr[i:i+24])
        lines.append(f"  {chunk},")
    lines.append("};\n")
    return "\n".join(lines)


def fmt_u8(arr, name: str, align: int = 64) -> str:
    lines = [f"static const uint8_t {name}[{len(arr)}] __attribute__((aligned({align}))) = {{"]
    for i in range(0, len(arr), 24):
        chunk = ", ".join(f"0x{v & 0xFF:02x}" for v in arr[i:i+24])
        lines.append(f"  {chunk},")
    lines.append("};\n")
    return "\n".join(lines)


def fmt_i32(arr, name: str) -> str:
    lines = [f"static const int32_t {name}[{len(arr)}] __attribute__((aligned(8))) = {{"]
    for i in range(0, len(arr), 12):
        chunk = ", ".join(str(int(v)) for v in arr[i:i+12])
        lines.append(f"  {chunk},")
    lines.append("};\n")
    return "\n".join(lines)


def main():
    verify_artifacts()
    mlp = json.loads((ART / "mlp.json").read_text(encoding="utf-8"))
    cnn = json.loads((ART / "cnn.json").read_text(encoding="utf-8"))
    val_i8 = list((ART / "validation_i8.bin").read_bytes())
    labels = list((ART / "labels_u8.bin").read_bytes())

    # MLP: weights1 [784, 100], bias1 [100], requant1 {M0, S}, weights2 [100, 10], bias2 [10]
    mlp_w1 = mlp["weights1"]["data"]
    mlp_b1 = mlp["bias1"]["data"]
    mlp_m0 = int(mlp["requant1"]["M0"])
    mlp_s  = int(mlp["requant1"]["S"])
    mlp_w2 = mlp["weights2"]["data"]
    mlp_b2 = mlp["bias2"]["data"]

    # CNN: conv_weights [8, 3, 3, 1] -> transpose to [K=9, N=8] per npu_weight_matrix
    conv_raw = cnn["conv_weights"]["data"]  # cout=8, kh=3, kw=3, cin=1 -> n*9 + q
    conv_kn = [0] * 72
    for q in range(9):
        for n in range(8):
            conv_kn[q * 8 + n] = conv_raw[n * 9 + q]
    cnn_b1 = cnn["conv_bias"]["data"]
    cnn_m0 = int(cnn["requant_conv"]["M0"])
    cnn_s  = int(cnn["requant_conv"]["S"])
    cnn_w2 = cnn["fc_weights"]["data"]      # [1352, 10]
    cnn_b2 = cnn["fc_bias"]["data"]         # [10]

    # Pre-pack B matrices:
    # MLP L1: M=1 (mt=1), N=100 (nt=13), K=784 (q=13) -> 13*13*512 = 86,528 B
    mlp_w1_packed = pack_b_matrix(mlp_w1, 784, 100)
    # MLP L2: M=1 (mt=1), N=10 (nt=2), K=100 (q=2) -> 2*2*512 = 2,048 B
    mlp_w2_packed = pack_b_matrix(mlp_w2, 100, 10)
    # CNN Conv: M=676 (mt=85!), N=8 (nt=1), K=9 (q=1) -> single tile is 512 B, replicated 85x at init in DDR!
    cnn_conv_tile_packed = pack_b_matrix(conv_kn, 9, 8)  # 512 B (replicated 85x = 43,520 B in DDR at boot)
    # CNN FC: M=1 (mt=1), N=10 (nt=2), K=1352 (q=22) -> 2*22*512 = 22,528 B
    cnn_fc_packed = pack_b_matrix(cnn_w2, 1352, 10)

    out = [
        "/* Auto-generated from p3/04_trained_workloads/artifacts (SHA-256 verified). Do not edit. */",
        "#ifndef ZEDBOARD_MNIST_TRAINED_DATA_H",
        "#define ZEDBOARD_MNIST_TRAINED_DATA_H",
        "#include <stdint.h>",
        "",
        f"#define MNIST_NUM_IMAGES 100",
        f"#define MLP_REQ_M0 INT32_C({mlp_m0})",
        f"#define MLP_REQ_S  ({mlp_s})",
        f"#define CNN_REQ_M0 INT32_C({cnn_m0})",
        f"#define CNN_REQ_S  ({cnn_s})",
        "",
        fmt_i8(mlp_w1, "MLP_W1"),
        fmt_i32(mlp_b1, "MLP_B1"),
        fmt_i8(mlp_w2, "MLP_W2"),
        fmt_i32(mlp_b2, "MLP_B2"),
        fmt_u8(mlp_w1_packed, "MLP_W1_PACKED"),
        fmt_u8(mlp_w2_packed, "MLP_W2_PACKED"),
        fmt_i8(conv_kn, "CNN_CONV_W_KN"),
        fmt_i32(cnn_b1, "CNN_CONV_B"),
        fmt_i8(cnn_w2, "CNN_FC_W"),
        fmt_i32(cnn_b2, "CNN_FC_B"),
        fmt_u8(cnn_conv_tile_packed, "CNN_CONV_TILE_PACKED"),
        fmt_u8(cnn_fc_packed, "CNN_FC_PACKED"),
        fmt_i8(val_i8, "MNIST_VAL_IMAGES"),
        fmt_u8(labels, "MNIST_VAL_LABELS", align=8),
        "#endif /* ZEDBOARD_MNIST_TRAINED_DATA_H */",
        "",
    ]
    OUT.write_text("\n".join(out), encoding="utf-8")
    print(f"Generated {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
