"""Build the installable Skill from a small, explicit set of public files."""

import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "mosaic-text-inference"
SOURCE = ROOT / "skills" / NAME
FILES = (
    "SKILL.md", "LICENSE", "requirements.txt", "agents/openai.yaml",
    "references/matching.md", "references/output.md",
    "scripts/glyphs.py", "scripts/matching.py", "scripts/mosaic.py",
)


def build(dest):
    if (SOURCE / "LICENSE").read_bytes() != (ROOT / "LICENSE").read_bytes():
        raise ValueError("Keep both license copies identical.")
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / (NAME + ".zip")
    with ZipFile(archive, "w", ZIP_DEFLATED) as z:
        for name in FILES:
            path = SOURCE / name
            if path.resolve() != path:
                raise ValueError(f"Refusing redirected path: {name}")
            info = ZipInfo(f"{NAME}/{name}", (2020, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, path.read_text(encoding="utf-8").encode("utf-8"), ZIP_DEFLATED)
    skill = archive.with_suffix(".skill")
    skill.write_bytes(archive.read_bytes())
    lines = [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n"
             for f in (archive, skill)]
    (dest / "SHA256SUMS").write_text("".join(lines), encoding="ascii", newline="\n")
    return archive


if __name__ == "__main__":
    print(build(ROOT / "dist"))
