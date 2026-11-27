import argparse
import os
import re
from pathlib import Path

import pysubs2

os.environ.setdefault("ARGOS_CHUNK_TYPE", "SPACY")
import argostranslate.package
import argostranslate.translate as argos


def ensure_translation(source, target):
    source_language = source.split("-", 1)[0].lower()
    target_language = target.split("-", 1)[0].lower()
    installed = argos.get_installed_languages()
    source_installed = next(
        (language for language in installed if language.code == source_language), None
    )
    target_installed = next(
        (language for language in installed if language.code == target_language), None
    )
    if source_installed and target_installed:
        try:
            return source_installed.get_translation(target_installed)
        except Exception:
            pass

    argostranslate.package.update_package_index()
    package = next(
        (
            candidate
            for candidate in argostranslate.package.get_available_packages()
            if candidate.from_code == source_language
            and candidate.to_code == target_language
        ),
        None,
    )
    if package is None:
        raise RuntimeError(
            f"No Argos Translate package is available for "
            f"{source_language}->{target_language}."
        )
    argostranslate.package.install_from_path(package.download())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--source", default="en")
    parser.add_argument("--target", default="zh")
    parser.add_argument("--encoding", default="utf-8")
    parser.add_argument("--bilingual", action="store_true")
    args = parser.parse_args()

    ensure_translation(args.source, args.target)
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    subs = pysubs2.load(args.input, encoding=args.encoding)
    markup = re.compile(r"(\{[^}]*\}|\\N|\\n)")
    for event in subs.events:
        if not event.is_comment and event.text.strip():
            original = event.text.strip()
            translated = "".join(
                part
                if not part or markup.fullmatch(part)
                else argos.translate(part, args.source, args.target)
                for part in markup.split(original)
            ).strip()
            event.text = f"{translated}\\N{original}" if args.bilingual else translated

    subs.save(str(destination), encoding=args.encoding)
    print(destination)


if __name__ == "__main__":
    main()
