#!/usr/bin/env python3
"""Generate the review skills from the catalog's review rules.

A rule with review criteria is a pair: `harnesses/rules/<owner>/context/<id>.mdc`
is the Cursor rule the coding agent reads — the rule's full authoring guidance:
boundaries, design, code shapes. `harnesses/rules/<owner>/review/<id>.md` is the
reviewer's half: a `## Review criteria` checklist plus the pointer to the context
rule that owns the design. A rule's prose is stored once, in its context file.
A context rule without a review twin is a context-only rule (e.g. a workflow
rule): it installs like any context rule and is listed in no review skill.

A target repository installs the review tree with the same shape under a different
root — `harnesses/rules/` becomes `.cursor/harness-rules/` — so the relative links
inside a review text keep resolving after installation and nothing has to be copied
or rewritten. Context rules flatten one level: `harnesses/rules/<owner>/context/`
becomes `.cursor/rules/<owner>/`. The only generated artifact is one index file
per review skill.

Usage:
    uv run --no-project python tools/build_review_skills.py           # write
    uv run --no-project python tools/build_review_skills.py --check   # verify

`--check` exits non-zero when the committed skills differ from the rules.
Generated files must never be edited by hand: re-run the script instead.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "harnesses" / "rules"
SKILLS = ROOT / "harnesses" / "skills"

PROFILES = ("code", "tests")
SKILL_PREFIX = "python-review-"
CONTEXT_PREFIX = "MUST USE for"
REVIEW_PREFIX = "MUST USE for reviewing "

# Installed shape of the catalog tree. The two roots differ, everything below them
# is identical — that is what keeps the review texts' relative links valid.
CATALOG_RULES = PurePosixPath("harnesses/rules")
INSTALL_CONTEXT = PurePosixPath(".cursor/rules")
INSTALL_REVIEW = PurePosixPath(".cursor/harness-rules")
INSTALL_SKILLS = PurePosixPath(".cursor/skills")

LINK = re.compile(r"\]\(([^)]+)\)")

PROFILE_TEXT = {
    "code": {
        "summary": (
            "architecture and layer boundaries, external-system adapters, and the general "
            "Python conventions"
        ),
        "when": (
            "the change touches production code: modules or layers, entities, use cases, the "
            "container, adapters, ORM models, migrations, HTTP clients, cache, bots, CLI, "
            "metrics, errors, settings, logging, or tooling"
        ),
    },
    "tests": {
        "summary": "pytest scenario shape, test boundaries, fixtures, factories, and time control",
        "when": (
            "the change adds or edits tests, fixtures, or factories, or changes "
            "production code that existing tests cover"
        ),
    },
}


@dataclass(frozen=True)
class Rule:
    rule_id: str
    owner: str
    reviewer: str
    description: str
    path: Path
    body: str

    @property
    def review_path(self) -> PurePosixPath:
        """Where the catalog stores the text, relative to the repository root."""
        return CATALOG_RULES / self.owner / "review" / f"{self.rule_id}.md"

    @property
    def context_path(self) -> Path:
        return RULES / self.owner / "context" / f"{self.rule_id}.mdc"

    @property
    def installed_review(self) -> PurePosixPath:
        return INSTALL_REVIEW / self.owner / "review" / f"{self.rule_id}.md"

    @property
    def installed_context(self) -> PurePosixPath:
        return INSTALL_CONTEXT / self.owner / f"{self.rule_id}.mdc"


@dataclass(frozen=True)
class CompanionSkill:
    """A catalog skill that a review skill also loads, declared by its frontmatter."""

    skill_id: str
    description: str
    reviewer: str
    path: Path


class BuildError(RuntimeError):
    """A rule pair is malformed or a link cannot be resolved."""


def parts(path: Path) -> tuple[str, str]:
    """The frontmatter block and the body of a rule file."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise BuildError(f"{rel(path)}: expected YAML frontmatter")
    head, sep, body = text[4:].partition("\n---\n")
    if not sep:
        raise BuildError(f"{rel(path)}: unterminated frontmatter")
    return head, body.lstrip("\n")


def declared(head: str, key: str) -> str | None:
    """The value of a top-level key in a frontmatter block, unquoted.

    A key written without a value (`globs:` followed by a list) declares itself as
    an empty string, so callers can tell "declared" from "absent".
    """
    match = re.search(rf"^{re.escape(key)}:[ \t]*(.*)$", head, re.MULTILINE)
    if match is None:
        return None
    value = match.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def described_as(head: str, path: Path, prefix: str) -> str:
    description = declared(head, "description")
    if description is None:
        raise BuildError(f"{rel(path)}: frontmatter needs a 'description'")
    if not description.startswith(prefix):
        raise BuildError(f"{rel(path)}: description must start with {prefix!r}")
    return description


def load_rule(path: Path) -> Rule:
    head, body = parts(path)
    rule_id = declared(head, "id")
    if rule_id != path.stem:
        raise BuildError(f"{rel(path)}: id {rule_id!r} does not match the file name")
    reviewer = declared(head, "reviewer")
    if reviewer not in PROFILES:
        raise BuildError(f"{rel(path)}: reviewer must be one of {', '.join(PROFILES)}")
    return Rule(
        rule_id,
        path.parent.parent.name,
        reviewer,
        described_as(head, path, REVIEW_PREFIX),
        path,
        body,
    )


def check_context(path: Path) -> None:
    """A context rule is a Cursor rule: it needs a description and a trigger."""
    head, _ = parts(path)
    described_as(head, path, CONTEXT_PREFIX)
    if declared(head, "globs") is None and declared(head, "alwaysApply") != "true":
        raise BuildError(f"{rel(path)}: needs 'globs' or 'alwaysApply: true'")


def load_companion_skills() -> dict[str, CompanionSkill]:
    """Skills that declare `reviewer:` join that review skill as themselves.

    They are linked, not copied: the reviewer loads the skill, which owns its own
    on-demand workflow.
    """
    found: dict[str, CompanionSkill] = {}
    for path in sorted(SKILLS.glob("*/SKILL.md")):
        if path.parent.name.startswith(SKILL_PREFIX):
            continue
        head, _ = parts(path)
        reviewer = declared(head, "reviewer")
        if reviewer is None:
            continue
        if reviewer not in PROFILES:
            raise BuildError(f"{rel(path)}: reviewer must be one of {', '.join(PROFILES)}")
        found[path.parent.name] = CompanionSkill(
            path.parent.name,
            described_as(head, path, CONTEXT_PREFIX),
            reviewer,
            path,
        )
    return found


def install_map(rules: dict[str, Rule]) -> dict[PurePosixPath, PurePosixPath]:
    """Installed path → catalog path, for everything a review text may link to."""
    mapping = {
        rule.installed_review: rule.review_path for rule in rules.values()
    }
    for rule in rules.values():
        mapping[rule.installed_context] = CATALOG_RULES / rule.owner / "context" / f"{rule.rule_id}.mdc"
    for path in sorted(RULES.glob("*/context/*.mdc")):
        owner = path.parent.parent.name
        mapping.setdefault(
            INSTALL_CONTEXT / owner / path.name,
            CATALOG_RULES / owner / "context" / path.name,
        )
    for directory in sorted(path for path in SKILLS.glob("*") if path.is_dir()):
        for nested in sorted(directory.rglob("*")):
            if nested.is_file():
                install = INSTALL_SKILLS / directory.name / PurePosixPath(
                    str(nested.relative_to(directory))
                )
                mapping[install] = PurePosixPath(str(nested.relative_to(ROOT)))
    return mapping


def normalize(base: PurePosixPath, target: str) -> PurePosixPath:
    parts: list[str] = []
    for part in list(base.parts) + target.split("/"):
        if part in {"", "."}:
            continue
        if part == "..":
            if not parts:
                raise BuildError(f"link escapes the repository: {target!r}")
            parts.pop()
            continue
        parts.append(part)
    return PurePosixPath(*parts)


def check_links(
    path: Path,
    text: str,
    catalog_base: Path,
    installed_base: PurePosixPath,
    installed: dict[PurePosixPath, PurePosixPath],
) -> None:
    """A link must resolve in the catalog and, unchanged, in an installed target.

    Each half installs under its own root, so a link that resolves in the catalog
    resolves after installation as long as its target is installed too. Anything
    else — a template, a file the install does not carry, a path that assumes the
    catalog-only `context/` level — is refused here rather than becoming a dead
    link after installation.
    """
    for target in LINK.findall(text):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        path_only, _, _fragment = target.partition("#")
        if not path_only:
            continue
        if not (catalog_base / path_only).exists():
            raise BuildError(f"{rel(path)}: link {target!r} does not resolve")
        if normalize(installed_base, path_only) not in installed:
            raise BuildError(
                f"{rel(path)}: link {target!r} resolves in the catalog but not "
                "in an installed target"
            )


def load_rules() -> dict[str, Rule]:
    rules: dict[str, Rule] = {}
    for path in sorted(RULES.glob("*/review/*.md")):
        rule = load_rule(path)
        if rule.rule_id in rules:
            raise BuildError(f"{rel(path)}: duplicate rule id {rule.rule_id!r}")
        rules[rule.rule_id] = rule
    if not rules:
        raise BuildError("no review rules found")

    for path in sorted(RULES.glob("*/context/*.mdc")):
        check_context(path)
        twin = rules.get(path.stem)
        if twin is not None and twin.owner != path.parent.parent.name:
            raise BuildError(f"{rel(path)}: pair lives under {twin.owner!r}")

    installed = install_map(rules)
    for path in sorted(RULES.glob("*/context/*.mdc")):
        if path.stem in rules:
            continue
        _, body = parts(path)
        check_links(
            path,
            body,
            path.parent,
            INSTALL_CONTEXT / path.parent.parent.name,
            installed,
        )
    for rule in rules.values():
        if not rule.context_path.is_file():
            raise BuildError(f"{rel(rule.path)}: missing context rule {rel(rule.context_path)}")
        check_links(
            rule.path,
            rule.body,
            rule.path.parent,
            rule.installed_review.parent,
            installed,
        )
        if str(rule.installed_context) not in rule.body:
            raise BuildError(
                f"{rel(rule.path)}: review text must point at its design contract, "
                f"the context rule `{rule.installed_context}`"
            )
        _, context_body = parts(rule.context_path)
        check_links(
            rule.context_path,
            context_body,
            rule.context_path.parent,
            rule.installed_context.parent,
            installed,
        )
    return rules


def subject_of(rule: Rule) -> str:
    return subject_sentence(rule.description[len(REVIEW_PREFIX) :].strip().rstrip("."))


def subject_sentence(subject: str) -> str:
    return subject[:1].upper() + subject[1:]


def skill_index(
    profile: str, selected: list[Rule], companions: list[CompanionSkill]
) -> str:
    text = PROFILE_TEXT[profile]
    rows = [
        f"| `{rule.rule_id}` | {subject_of(rule)} | `{rule.installed_review}` "
        f"| `{rule.installed_context}` |"
        for rule in selected
    ]
    index = (
        f"---\n"
        f"name: {SKILL_PREFIX}{profile}\n"
        f"description: MUST USE for reviewing a change against the {profile} rules — "
        f"{text['summary']}.\n"
        f"---\n\n"
        f"# {profile.capitalize()} review\n\n"
        f"Load this skill when {text['when']}.\n\n"
        f"Paths below are relative to the target repository root.\n\n"
        f"## How to review\n\n"
        f"1. Read the change, then match it against the **Applies to** column. The\n"
        f"   trigger paths in a rule's context file hint, they do not decide, so judge\n"
        f"   by the subject and prefer reading a rule you are unsure about.\n"
        f"2. For every matching rule, read the review text at the **Review text** path —\n"
        f"   the `## Review criteria` checklist — and the paired **Context rule** path,\n"
        f"   which owns the design the criteria check. Verify every item against the\n"
        f"   change. Read only the rules you need.\n"
        f"3. Review only rules installed in this project: the **Context rule** path must\n"
        f"   exist under `.cursor/rules/`. Skip the rest.\n"
        f"4. Every rule has exactly one reviewer, and the rules below are yours. A rule\n"
        f"   that is not in this table belongs to the other review skill, so running\n"
        f"   both reviewers never checks one rule twice.\n"
        f"5. Report every violation as `path:line — rule ID — what to change`, then list\n"
        f"   the rules you checked and the reason for each skip.\n\n"
        f"| Rule ID | Applies to | Review text | Context rule |\n"
        f"|---|---|---|---|\n" + "\n".join(rows) + "\n"
    )
    if companions:
        index += (
            "\n## Companion skills\n\n"
            "These are catalog skills, not rules in this skill's table. Load the\n"
            "skill when its description matches the change.\n\n"
            "| Skill | Use when | Skill file |\n"
            "|---|---|---|\n"
            + "\n".join(
                f"| `{skill.skill_id}` | "
                f"{subject_sentence(skill.description.removeprefix('MUST USE for ').rstrip('.'))} | "
                f"`{INSTALL_SKILLS / skill.skill_id / 'SKILL.md'}` |"
                for skill in companions
            )
            + "\n"
        )
    return index


def build() -> dict[Path, str]:
    rules = load_rules()
    companions = load_companion_skills()
    output: dict[Path, str] = {}
    for profile in PROFILES:
        selected = sorted(
            (rule for rule in rules.values() if rule.reviewer == profile),
            key=lambda rule: (rule.owner, rule.rule_id),
        )
        linked = [skill for skill in companions.values() if skill.reviewer == profile]
        output[SKILLS / f"{SKILL_PREFIX}{profile}" / "SKILL.md"] = skill_index(
            profile, selected, linked
        )
    return output


def existing() -> dict[Path, str]:
    found: dict[Path, str] = {}
    for directory in sorted(SKILLS.glob(f"{SKILL_PREFIX}*")):
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                found[path] = path.read_text(encoding="utf-8")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on drift instead of writing")
    args = parser.parse_args()

    try:
        wanted = build()
    except BuildError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    on_disk = existing()
    if args.check:
        problems: list[str] = []
        for path, text in sorted(wanted.items()):
            if path not in on_disk:
                problems.append(f"missing: {rel(path)}")
            elif on_disk[path] != text:
                problems.append(f"outdated: {rel(path)}")
        for path in sorted(set(on_disk) - set(wanted)):
            problems.append(f"stale: {rel(path)}")
        if problems:
            print("review skills differ from the rules:", file=sys.stderr)
            for problem in problems:
                print(f"  {problem}", file=sys.stderr)
            print("run tools/build_review_skills.py to regenerate", file=sys.stderr)
            return 1
        print(f"review skills up to date ({len(wanted)} files, {len(PROFILES)} profiles)")
        return 0

    removed = 0
    for path in sorted(set(on_disk) - set(wanted)):
        path.unlink()
        removed += 1
    written = 0
    for path, text in sorted(wanted.items()):
        if on_disk.get(path) != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            written += 1
    for directory in sorted(SKILLS.glob(f"{SKILL_PREFIX}*"), reverse=True):
        for path in sorted(directory.rglob("*"), reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
    print(f"wrote {written} file(s), removed {removed}; {len(wanted)} total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
