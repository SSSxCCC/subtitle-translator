import argparse
import pysrt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("translated")
    parser.add_argument("output")
    args = parser.parse_args()

    original = pysrt.open(args.source, encoding="utf-8")
    translated = pysrt.open(args.translated, encoding="utf-8")
    if len(original) != len(translated):
        raise ValueError(
            f"Cue count differs: source={len(original)}, translated={len(translated)}"
        )

    for source_cue, translated_cue in zip(original, translated):
        source_cue.text = (
            f"{translated_cue.text.strip()}\n{source_cue.text.strip()}"
        )

    original.save(args.output, encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
