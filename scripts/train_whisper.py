
import argparse

from train_common import Split, config
from transformers import (Seq2SeqTrainer, Seq2SeqTrainingArguments,
                          WhisperForConditionalGeneration, WhisperProcessor)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="openai/whisper-small")
    parser.add_argument("--output", default="models/whisper-el")
    parser.add_argument("--epochs", type=float, default=8)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    processor = WhisperProcessor.from_pretrained(args.base)
    model = WhisperForConditionalGeneration.from_pretrained(args.base)
    model.generation_config.forced_decoder_ids = None
    model.config.use_cache = False

    def collate(batch):
        features = processor.feature_extractor(
            [a for a, _ in batch], sampling_rate=config.SAMPLE_RATE,
            return_tensors="pt").input_features
        labels = []
        for _, row in batch:
            processor.tokenizer.set_prefix_tokens(language=row["language"],
                                                  task="transcribe")
            labels.append({"input_ids": processor.tokenizer(
                row["transcript"], truncation=True, max_length=448).input_ids})
        padded = processor.tokenizer.pad(labels, return_tensors="pt")
        ids = padded.input_ids.masked_fill(padded.attention_mask.ne(1), -100)
        start = model.config.decoder_start_token_id
        if (ids[:, 0] == start).all():
            ids = ids[:, 1:]
        return {"input_features": features, "labels": ids}

    trainer = Seq2SeqTrainer(
        model=model, data_collator=collate,
        train_dataset=Split("train"), eval_dataset=Split("validation"),
        args=Seq2SeqTrainingArguments(
            output_dir=args.output, per_device_train_batch_size=args.batch,
            per_device_eval_batch_size=args.batch, learning_rate=1e-5,
            num_train_epochs=args.epochs, eval_strategy="epoch",
            save_strategy="epoch", load_best_model_at_end=True,
            save_total_limit=2, remove_unused_columns=False, report_to=[]))
    trainer.train()
    trainer.save_model(args.output)
    processor.save_pretrained(args.output)
    processor.feature_extractor.save_pretrained(args.output)


if __name__ == "__main__":
    main()
