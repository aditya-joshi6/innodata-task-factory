from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = Path(__file__).resolve().parent / "templates"


@dataclass
class Config:
    raw: dict
    root: Path

    @classmethod
    def load(cls, path: Path | None = None) -> "Config":
        path = Path(path).resolve() if path else ROOT / "factory.toml"
        return cls(tomllib.loads(path.read_text()), path.parent)

    # repo
    @property
    def repo(self) -> dict:
        return self.raw["repo"]

    @property
    def base_commit(self) -> str:
        return self.repo["base_commit"]

    @property
    def short(self) -> str:
        return self.base_commit[:7]

    @property
    def env(self) -> dict:
        return self.raw["env"]

    @property
    def gen(self) -> dict:
        return self.raw["generate"]

    @property
    def llm(self) -> dict:
        return self.raw["llm"]

    # paths
    @property
    def work(self) -> Path:
        return self.root / "work"

    @property
    def clone_dir(self) -> Path:
        return self.work / self.repo["name"]

    @property
    def base_image(self) -> str:
        return f"task-factory/{self.repo['name']}-base:{self.short}"

    @property
    def tasks_dir(self) -> Path:
        override = self.raw.get("output", {}).get("tasks_dir")
        if override:
            return Path(override).resolve()
        return self.root / "tasks" / f"{self.repo['name']}@{self.repo['base_ref']}-{self.short}"

    @property
    def baseline_file(self) -> Path:
        return self.work / f"baseline-{self.short}.json"
