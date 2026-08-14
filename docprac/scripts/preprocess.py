import json
import os
import random
import sys

# Add root folder to sys.path so we can import tokenizer
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from data.tokenizer import SimpleBPETokenizer

def preprocess_data(raw_path: str, data_dir: str, vocab_size: int = 512, max_length: int = 64, split_ratio: float = 0.8):
    print("Starting Data Preprocessing Pipeline...")
    
    # 1. Load raw dataset
    if not os.path.exists(raw_path):
        print(f"Error: Raw dataset not found at {raw_path}")
        return
        
    with open(raw_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
    
    print(f"Loaded {len(raw_data)} raw records.")
    
    # 2. Data Cleaning: Remove empty, normalize text, remove duplicates
    cleaned_data = []
    seen_prompts = set()
    duplicates_removed = 0
    empty_removed = 0
    
    for item in raw_data:
        prompt = item.get("prompt", "").strip().lower()
        response = item.get("response", "").strip() # response case matches original to be high-quality
        
        if not prompt or not response:
            empty_removed += 1
            continue
            
        if prompt in seen_prompts:
            duplicates_removed += 1
            continue
            
        seen_prompts.add(prompt)
        cleaned_data.append({"prompt": prompt, "response": response})
        
    print(f"Data cleaning complete:")
    print(f"  - Empty rows removed: {empty_removed}")
    print(f"  - Duplicate prompts removed: {duplicates_removed}")
    print(f"  - Remaining records: {len(cleaned_data)}")
    
    # Save cleaned dataset
    cleaned_path = os.path.join(data_dir, "cleaned.json")
    with open(cleaned_path, "w", encoding="utf-8") as f:
        json.dump(cleaned_data, f, indent=2, ensure_ascii=False)
    print(f"Saved cleaned data to {cleaned_path}")
    
    # 3. Tokenizer Training
    print("Training Custom BPE Tokenizer...")
    # Gather all text to train tokenizer
    all_texts = []
    for item in cleaned_data:
        all_texts.append(item["prompt"])
        all_texts.append(item["response"])
        
    tokenizer = SimpleBPETokenizer()
    tokenizer.train(all_texts, vocab_size=vocab_size)
    
    vocab_path = os.path.join(data_dir, "vocab.json")
    tokenizer.save(vocab_path)
    print(f"Tokenizer trained. Vocab size: {len(tokenizer.vocab)}. Saved to {vocab_path}")
    
    # 4. Format and Tokenize Dialogue
    # Sequence format: "[BOS] prompt [SEP] response [EOS]"
    # Let's define a special separator token, or just format: "[BOS] user: {prompt}\nassistant: {response} [EOS]"
    # We will use "\n" or simple markers. Let's use simple formatting:
    # "prompt -> response"
    tokenized_samples = []
    lengths = []
    
    for item in cleaned_data:
        prompt = item["prompt"]
        response = item["response"]
        full_text = f"user: {prompt}\nassistant: {response}"
        
        ids, mask = tokenizer.encode(full_text, max_length=max_length, add_special=True)
        tokenized_samples.append({
            "prompt": prompt,
            "response": response,
            "input_ids": ids,
            "attention_mask": mask
        })
        lengths.append(len([i for i in ids if i != tokenizer.vocab["[PAD]"]]))
        
    print(f"Dataset tokenized.")
    print(f"  - Average sequence length: {sum(lengths)/len(lengths):.2f} tokens")
    print(f"  - Max sequence length: {max(lengths)} tokens")
    
    # 5. Dataset Splitting (Train / Validation)
    random.seed(42)
    random.shuffle(tokenized_samples)
    
    split_idx = int(len(tokenized_samples) * split_ratio)
    train_samples = tokenized_samples[:split_idx]
    val_samples = tokenized_samples[split_idx:]
    
    # Save splits
    train_path = os.path.join(data_dir, "train.json")
    val_path = os.path.join(data_dir, "validation.json")
    
    with open(train_path, "w", encoding="utf-8") as f:
        json.dump(train_samples, f, indent=2, ensure_ascii=False)
        
    with open(val_path, "w", encoding="utf-8") as f:
        json.dump(val_samples, f, indent=2, ensure_ascii=False)
        
    print(f"Dataset splits created:")
    print(f"  - Train split saved to {train_path} ({len(train_samples)} samples)")
    print(f"  - Validation split saved to {val_path} ({len(val_samples)} samples)")
    print("Preprocessing pipeline completed successfully.")

if __name__ == "__main__":
    raw_file = "data/raw.json"
    data_folder = "data"
    preprocess_data(raw_file, data_folder, vocab_size=512, max_length=64, split_ratio=0.8)
