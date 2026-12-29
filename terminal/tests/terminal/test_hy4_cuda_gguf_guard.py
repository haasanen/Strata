"""Keep the CUDA GGUF decode launch chain within its static shared-memory limit.

The launch chain is preprocessed from the real engine header with both CUDA and
non-CUDA settings.  CUDA must not instantiate the MT=16 kernels: their static
shared arrays exceed the sm_89 limit.  Non-CUDA keeps the MT=16 fallback.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HEADER = REPO / "engine" / "src" / "hy4flash" / "run" / "skmoe.hip.h"
CPP = shutil.which("cpp")


class Hy4CudaGgufGuard(unittest.TestCase):
    def preprocess(self, cuda: int) -> str:
        text = HEADER.read_text(encoding="utf-8")
        start = text.index("        if (M <= dec_lim")
        end = text.index("#undef HY4_GGUF_DEC_WL", start) + len("#undef HY4_GGUF_DEC_WL")
        chain = text[start:end]
        result = subprocess.run(
            [CPP, "-P", "-x", "c++", f"-DHY4_CUDA={cuda}", "-"],
            input=chain,
            capture_output=True,
            text=True,
            check=True,
        )
        return re.sub(r"\s+", "", result.stdout)

    @unittest.skipIf(CPP is None, "needs the C preprocessor")
    def test_cuda_excludes_the_shared_memory_overflowing_mt16_kernels(self):
        cuda = self.preprocess(1)
        other = self.preprocess(0)
        self.assertNotIn("gguf_dec<16>", cuda)
        self.assertIn("gguf_dec<8>", cuda)
        self.assertIn("gguf_dec<16>", other)
        self.assertIn("gguf_dec<8>", other)


if __name__ == "__main__":
    unittest.main()
