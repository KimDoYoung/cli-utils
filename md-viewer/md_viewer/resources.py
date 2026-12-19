"""문서가 참조하는 로컬 파일을 결과 HTML 에서 어떤 주소로 가리킬지 결정한다."""

import base64
import hashlib
import mimetypes
import os
import shutil
from pathlib import Path
from urllib.parse import quote


class LinkResources:
    """원본 파일을 file:// 절대경로로 가리킨다 (임시 보기용)."""

    def __init__(self, output: Path) -> None:
        self.output = output

    def media(self, path: Path) -> str:
        return path.as_uri()

    def link(self, path: Path) -> str:
        return path.as_uri()


class CopyResources(LinkResources):
    """이미지 등을 <출력이름>_files/ 로 복사하고 상대경로로 가리킨다."""

    def media(self, path: Path) -> str:
        folder = self.output.with_name(f"{self.output.stem}_files")
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()[:8]
        # 이름에 해시를 넣어 서로 다른 파일이 덮어써지는 일을 막는다.
        target = folder / f"{path.stem}-{digest}{path.suffix}"
        if not target.exists():
            folder.mkdir(exist_ok=True)
            shutil.copyfile(path, target)
        return quote(f"{folder.name}/{target.name}")

    def link(self, path: Path) -> str:
        try:
            return quote(Path(os.path.relpath(path, self.output.parent)).as_posix())
        except ValueError:  # Windows 에서 드라이브가 다른 경우
            return path.as_uri()


class EmbedResources(CopyResources):
    """이미지 등을 base64 data URI 로 포함한다."""

    def media(self, path: Path) -> str:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"
