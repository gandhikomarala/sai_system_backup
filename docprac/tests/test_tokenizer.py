import unittest
import os
import tempfile
import sys

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from data.tokenizer import SimpleBPETokenizer

class TestSimpleBPETokenizer(unittest.TestCase):
    def setUp(self):
        self.tokenizer = SimpleBPETokenizer()
        self.sample_texts = [
            "docker is cool",
            "learn machine learning",
            "docker compose is useful"
        ]
        # Train tokenizer on sample texts with small vocab
        self.tokenizer.train(self.sample_texts, vocab_size=50)

    def test_vocab_initialization(self):
        # Checks that special tokens are in the vocabulary
        for tok in ["[PAD]", "[UNK]", "[BOS]", "[EOS]"]:
            self.assertIn(tok, self.tokenizer.vocab)
            self.assertEqual(self.tokenizer.inverse_vocab[self.tokenizer.vocab[tok]], tok)

    def test_encode_decode(self):
        # Test encode and decode loop consistency
        test_phrase = "docker is learning"
        ids, mask = self.tokenizer.encode(test_phrase, add_special=False)
        
        self.assertTrue(len(ids) > 0)
        self.assertEqual(len(ids), len(mask))
        self.assertTrue(all(m == 1 for m in mask))
        
        decoded = self.tokenizer.decode(ids)
        # Note: BPE tokenizer should reconstruct words correctly (modulo unknown characters)
        self.assertIn("docker", decoded)
        self.assertIn("is", decoded)

    def test_padding_and_truncation(self):
        test_phrase = "docker"
        max_len = 10
        ids, mask = self.tokenizer.encode(test_phrase, max_length=max_len, add_special=True)
        
        self.assertEqual(len(ids), max_len)
        self.assertEqual(len(mask), max_len)
        self.assertEqual(ids[0], self.tokenizer.vocab["[BOS]"])
        self.assertEqual(ids[-1], self.tokenizer.vocab["[PAD]"])
        self.assertEqual(mask[-1], 0)

    def test_save_load(self):
        # Create temporary file to test saving
        temp_dir = tempfile.gettempdir()
        temp_path = os.path.join(temp_dir, "test_vocab.json")
        
        try:
            self.tokenizer.save(temp_path)
            self.assertTrue(os.path.exists(temp_path))
            
            # Load into new tokenizer
            new_tokenizer = SimpleBPETokenizer()
            new_tokenizer.load(temp_path)
            
            self.assertEqual(new_tokenizer.vocab, self.tokenizer.vocab)
            self.assertEqual(new_tokenizer.merges, self.tokenizer.merges)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

if __name__ == "__main__":
    unittest.main()
