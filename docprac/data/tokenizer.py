import json
import os
from typing import List, Dict, Tuple

class SimpleBPETokenizer:
    def __init__(self):
        self.special_tokens = ["[PAD]", "[UNK]", "[BOS]", "[EOS]"]
        self.vocab = {tok: idx for idx, tok in enumerate(self.special_tokens)}
        self.inverse_vocab = {idx: tok for tok, idx in self.vocab.items()}
        self.merges = {}  # Tuple[str, str] -> str
        
    def train(self, texts: List[str], vocab_size: int = 256):
        """
        Trains the tokenizer on a list of texts until vocabulary reaches vocab_size.
        """
        # Start with base characters
        char_counts = {}
        processed_texts = []
        for text in texts:
            # Simple text splitting into words
            words = text.strip().split()
            word_chars = []
            for word in words:
                # </w> is the end of word boundary marker
                chars = list(word) + ["</w>"]
                word_chars.append(chars)
                for c in chars:
                    char_counts[c] = char_counts.get(c, 0) + 1
            processed_texts.append(word_chars)
            
        # Add unique characters to vocabulary sorted by frequency
        sorted_chars = sorted(char_counts.items(), key=lambda x: x[1], reverse=True)
        for char, _ in sorted_chars:
            if char not in self.vocab:
                idx = len(self.vocab)
                self.vocab[char] = idx
                self.inverse_vocab[idx] = char
                
        # Iteratively merge the most frequent adjacent pairs
        while len(self.vocab) < vocab_size:
            pairs = {}
            for word_chars_list in processed_texts:
                for chars in word_chars_list:
                    for i in range(len(chars) - 1):
                        pair = (chars[i], chars[i+1])
                        pairs[pair] = pairs.get(pair, 0) + 1
                        
            if not pairs:
                break
                
            best_pair = max(pairs, key=pairs.get)
            if pairs[best_pair] < 2:  # Stop if the pair occurs less than twice
                break
                
            new_token = "".join(best_pair)
            new_idx = len(self.vocab)
            self.vocab[new_token] = new_idx
            self.inverse_vocab[new_idx] = new_token
            self.merges[best_pair] = new_token
            
            # Apply the merge to the entire corpus
            new_processed_texts = []
            for word_chars_list in processed_texts:
                new_word_chars_list = []
                for chars in word_chars_list:
                    new_chars = []
                    i = 0
                    while i < len(chars):
                        if i < len(chars) - 1 and (chars[i], chars[i+1]) == best_pair:
                            new_chars.append(new_token)
                            i += 2
                        else:
                            new_chars.append(chars[i])
                            i += 1
                    new_word_chars_list.append(new_chars)
                new_processed_texts.append(new_word_chars_list)
            processed_texts = new_processed_texts

    def encode(self, text: str, max_length: int = None, add_special: bool = True) -> Tuple[List[int], List[int]]:
        """
        Encodes input text to token IDs and returns the attention mask.
        """
        words = text.strip().split()
        if not words:
            # Handle empty input
            ids = [self.vocab["[BOS]"], self.vocab["[EOS]"]] if add_special else []
            attention_mask = [1] * len(ids)
            if max_length is not None:
                padding_len = max_length - len(ids)
                ids.extend([self.vocab["[PAD]"]] * padding_len)
                attention_mask.extend([0] * padding_len)
            return ids, attention_mask

        tokens = []
        for word in words:
            chars = list(word) + ["</w>"]
            changed = True
            # Apply merges in order of creation (merges are ordered)
            while changed:
                changed = False
                for pair, new_tok in self.merges.items():
                    i = 0
                    new_chars = []
                    has_pair = False
                    while i < len(chars):
                        if i < len(chars) - 1 and (chars[i], chars[i+1]) == pair:
                            new_chars.append(new_tok)
                            i += 2
                            has_pair = True
                        else:
                            new_chars.append(chars[i])
                            i += 1
                    if has_pair:
                        chars = new_chars
                        changed = True
                        break  # Re-apply merges from the beginning
            tokens.extend(chars)
            
        ids = []
        if add_special:
            ids.append(self.vocab["[BOS]"])
            
        for tok in tokens:
            if tok in self.vocab:
                ids.append(self.vocab[tok])
            else:
                ids.append(self.vocab["[UNK]"])
                
        if add_special:
            ids.append(self.vocab["[EOS]"])
            
        attention_mask = [1] * len(ids)
        if max_length is not None:
            if len(ids) > max_length:
                ids = ids[:max_length]
                attention_mask = attention_mask[:max_length]
            else:
                padding_len = max_length - len(ids)
                ids.extend([self.vocab["[PAD]"]] * padding_len)
                attention_mask.extend([0] * padding_len)
                
        return ids, attention_mask
        
    def decode(self, ids: List[int]) -> str:
        """
        Decodes a list of token IDs back into a string.
        """
        tokens = []
        for idx in ids:
            tok = self.inverse_vocab.get(idx, "[UNK]")
            if tok not in self.special_tokens:
                tokens.append(tok)
                
        # Reconstruct words using the boundary marker
        raw_text = "".join(tokens)
        text = raw_text.replace("</w>", " ").strip()
        return text

    def save(self, filepath: str):
        """
        Saves the vocabulary and merges dictionary to a JSON file.
        """
        data = {
            "vocab": self.vocab,
            "merges": {f"{k[0]}|||{k[1]}": v for k, v in self.merges.items()}
        }
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            
    def load(self, filepath: str):
        """
        Loads the vocabulary and merges dictionary from a JSON file.
        """
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.vocab = data["vocab"]
        # JSON keys are always strings; ensure inverse vocab maps integers
        self.inverse_vocab = {int(v): k for k, v in self.vocab.items()}
        self.merges = {}
        for k, v in data["merges"].items():
            pair = tuple(k.split("|||"))
            self.merges[pair] = v
