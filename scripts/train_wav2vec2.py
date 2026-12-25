
import argparse
import json
from pathlib import Path

from train_common import Split, config
from transformers import (Trainer, TrainingArguments, Wav2Vec2CTCTokenizer,
                          Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC,
                          Wav2Vec2Processor)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--language", required=True)
    parser.add_argument("--base", default="facebook/wav2vec2-xls-r-300m")
    parser.add_argument("--output", required=True)
    parser.add_argument("--epochs", type=float, default=20)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    train = Split("train", args.language)
    valid = Split("validation", args.language)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    chars = sorted({c for r in train.rows for c in r["transcript"].lower()
                    if not c.isspace()})
    vocab = {c: i for i, c in enumerate(["<pad>", "<unk>", "|", *chars])}
    (out / "vocab.json").write_text(json.dumps(vocab, ensure_ascii=False), "utf-8")
    tokenizer = Wav2Vec2CTCTokenizer(
        str(out / "vocab.json"), pad_token="<pad>", unk_token="<unk>",
        word_delimiter_token="|", bos_token=None, eos_token=None)
    extractor = Wav2Vec2FeatureExtractor(
        sampling_rate=config.SAMPLE_RATE, do_normalize=True,
        return_attention_mask=True)
    processor = Wav2Vec2Processor(feature_extractor=extractor,
                                  tokenizer=tokenizer)
    model = Wav2Vec2ForCTC.from_pretrained(
        args.base, vocab_size=len(tokenizer), pad_token_id=vocab["<pad>"],
        ctc_loss_reduction="mean", ctc_zero_infinity=True,
        ignore_mismatched_sizes=True)
    model.freeze_feature_encoder()

    def collate(batch):
        inputs = processor.feature_extractor(
            [a for a, _ in batch], sampling_rate=config.SAMPLE_RATE,
            padding=True, return_tensors="pt")
        labels = tokenizer([r["transcript"].lower() for _, r in batch],
                           padding=True, return_tensors="pt")
        ids = labels.input_ids.masked_fill(labels.attention_mask.ne(1), -100)
        return {**inputs, "labels": ids}

    trainer = Trainer(
        model=model, data_collator=collate, train_dataset=train,
        eval_dataset=valid,
        args=TrainingArguments(
            output_dir=str(out), per_device_train_batch_size=args.batch,
            per_device_eval_batch_size=args.batch, learning_rate=3e-5,
            num_train_epochs=args.epochs, eval_strategy="epoch",
            save_strategy="epoch", load_best_model_at_end=True,
            save_total_limit=2, remove_unused_columns=False, report_to=[]))
    trainer.train()
    trainer.save_model(str(out))
    processor.save_pretrained(str(out))


if __name__ == "__main__":
    main()
