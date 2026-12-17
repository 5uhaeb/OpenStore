# Colab replacement for blocked Kaggle GPU benchmark — 2026-12-17

User elected Colab because Kaggle requested face verification. No verification bypass or paid resource purchase attempted. Kaggle last observed queued; not claimed complete.

Colab Tesla T4, 15360 MiB, driver 580.82.07; PyTorch 2.14.1+cu130 used only for synthetic numeric graphics computation, no AI inference. Exact source commit 555dbe5867cbaebf5719cec83a7e9c82a60ed490 fetched by SHA, checked out detached, regression suite 307 passed, 8 subtests, 0 failed in 8.26 s. No GitHub Actions workflow present at that commit.

CUDA sphere-shading math, 50 measured iterations after 3 warmups, compared with CPU reference (max absolute tolerance 0.001):
- 512x512: 0.0690 ms/iteration, max absolute error 9.522773325443268e-07, pass.
- 1024x1024: 0.1119 ms/iteration, max absolute error 3.6070123314857483e-06, pass.
- 2048x2048: 0.4288 ms/iteration, max absolute error 8.914852514863014e-06, pass.

Reproduce with python benchmarks/colab/graphics_math.py in a CUDA-enabled runtime with PyTorch. The script is the preserved equivalent of the executed notebook cell. GPU compute throughput is not actual WebGL, UI, or Android performance. /dev/kvm absent, adb absent, qemu-system-x86_64 absent; physical Android execution still not verified. No prior private Kaggle dataset download performed in this session. Existing Render diagnostics are separate from full-app release. No new APK release, no 10x size claim, and no paid resources requested. Experimental AI excluded.
