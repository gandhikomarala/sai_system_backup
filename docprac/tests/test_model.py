import unittest
import torch
import sys
import os

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from training.model import MiniGPT
from training.lora import inject_lora, extract_lora_weights

class TestMiniGPTModel(unittest.TestCase):
    def setUp(self):
        self.vocab_size = 100
        self.d_model = 32
        self.n_heads = 2
        self.n_layers = 1
        self.d_ff = 64
        self.max_seq_len = 16
        
        self.model = MiniGPT(
            vocab_size=self.vocab_size,
            d_model=self.d_model,
            n_heads=self.n_heads,
            n_layers=self.n_layers,
            d_ff=self.d_ff,
            max_seq_len=self.max_seq_len,
            dropout=0.0
        )

    def test_model_forward_logits_shape(self):
        # Forward pass shape check
        batch_size = 2
        seq_len = 8
        input_ids = torch.randint(0, self.vocab_size, (batch_size, seq_len))
        
        logits, loss = self.model(input_ids)
        
        self.assertEqual(logits.shape, (batch_size, seq_len, self.vocab_size))
        self.assertIsNone(loss)

    def test_model_forward_with_targets(self):
        # Forward pass with targets (calculating cross-entropy loss)
        batch_size = 2
        seq_len = 8
        input_ids = torch.randint(0, self.vocab_size, (batch_size, seq_len))
        targets = torch.randint(0, self.vocab_size, (batch_size, seq_len))
        
        logits, loss = self.model(input_ids, targets=targets)
        
        self.assertEqual(logits.shape, (batch_size, seq_len, self.vocab_size))
        self.assertIsNotNone(loss)
        self.assertTrue(loss.item() > 0)

    def test_lora_injection(self):
        # Inject LoRA and check only LoRA parameters are trainable
        inject_lora(self.model, r=2, alpha=4)
        
        # Check that original weights are frozen and lora weights are trainable
        for name, param in self.model.named_parameters():
            if "lora_" in name:
                self.assertTrue(param.requires_grad)
            else:
                self.assertFalse(param.requires_grad)
                
        # Forward pass works after LoRA injection
        input_ids = torch.randint(0, self.vocab_size, (2, 8))
        logits, _ = self.model(input_ids)
        self.assertEqual(logits.shape, (2, 8, self.vocab_size))

        # Check weights extraction
        lora_weights = extract_lora_weights(self.model)
        self.assertTrue(len(lora_weights) > 0)
        for k in lora_weights.keys():
            self.assertIn("lora_", k)

if __name__ == "__main__":
    unittest.main()
