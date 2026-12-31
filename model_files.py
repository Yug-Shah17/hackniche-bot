"""Download the pinned ONNX and tokenizer assets only during explicit setup."""

import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).parent / ".models"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = {
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "onnx/model_qint8_arm64.onnx": "4278337fd0ff3c68bfb6291042cad8ab363e1d9fbc43dcb499fe91c871902474",
}


def assets(download=False):
    paths = []
    for name, expected in FILES.items():
        path = ROOT / Path(name).name
        if download and not path.exists():
            url = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}/{name}"
            with urlopen(url, timeout=60) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"Invalid download for {name}")
            ROOT.mkdir(exist_ok=True)
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected content in {name}")
        paths.append(str(path))
    return paths


if __name__ == "__main__":
    assets(download=True)
    print("MiniLM model and tokenizer verified.")
