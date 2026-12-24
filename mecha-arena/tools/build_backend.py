"""最小的打包后端，给 uvx 和 pip 用。只用标准库，所以安装时不用再下载任何东西。
装好以后，引擎在 mecha/，参赛包的其余文件（规则、起手模板、陪练、播放器）在 mecha/_kit/。"""
import base64, hashlib, os, re, sys, zipfile
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, R)
from mecha import kit
WHEN = (2026, 12, 24, 0, 0, 0)


def field(k): return re.search(rf'^{k} = "(.*)"$', open(os.path.join(R, "pyproject.toml"), encoding="utf-8").read(), re.M).group(1)


def add(z, name, data):
    """时间和权限写死，同样的源文件打出来的包每次都一模一样"""
    i = zipfile.ZipInfo(name, WHEN); i.external_attr = 0o100644 << 16; i.compress_type = zipfile.ZIP_DEFLATED; i.create_system = 3; z.writestr(i, data)


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    n, v = field("name").replace("-", "_"), field("version"); info = f"{n}-{v}.dist-info"; out = f"{n}-{v}-py3-none-any.whl"
    fs = {k if k.startswith("mecha/") else "mecha/_kit/" + k: b for k, b in kit.files().items() if k != kit.SUMS}; lic = os.path.join(R, "..", "LICENSE")
    fs[info + "/METADATA"] = f"Metadata-Version: 2.1\nName: {field('name')}\nVersion: {v}\nSummary: {field('description')}\nLicense: MIT\nRequires-Python: {field('requires-python')}\nProject-URL: Homepage, {field('Homepage')}\n".encode()
    fs[info + "/WHEEL"] = b"Wheel-Version: 1.0\nGenerator: mecha-arena\nRoot-Is-Purelib: true\nTag: py3-none-any\n"; fs[info + "/entry_points.txt"] = f"[console_scripts]\nmecha-arena = {field('mecha-arena')}\n".encode()
    if os.path.isfile(lic): fs[info + "/LICENSE"] = kit.read(lic)
    rec = "".join(f"{k},sha256={base64.urlsafe_b64encode(hashlib.sha256(b).digest()).rstrip(b'=').decode()},{len(b)}\n" for k, b in fs.items()) + f"{info}/RECORD,,\n"
    with zipfile.ZipFile(os.path.join(wheel_directory, out), "w") as z:
        for k, b in fs.items(): add(z, k, b)
        add(z, info + "/RECORD", rec.encode())
    return out
