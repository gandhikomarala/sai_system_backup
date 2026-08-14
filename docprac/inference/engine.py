import torch
import torch.nn.functional as F
import os
import sys
import time
from typing import List, Dict, Generator, Tuple

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from configs.config import ModelConfig, TrainingConfig
from data.tokenizer import SimpleBPETokenizer
from training.model import MiniGPT
from training.lora import inject_lora, load_lora_weights

class InferenceEngine:
    def __init__(self, use_lora: bool = False):
        self.m_cfg = ModelConfig()
        self.t_cfg = TrainingConfig()
        self.use_lora = use_lora
        
        # Load Tokenizer
        self.tokenizer = SimpleBPETokenizer()
        vocab_path = os.path.join(self.t_cfg.data_dir, "vocab.json")
        if not os.path.exists(vocab_path):
            raise FileNotFoundError(f"Vocabulary file not found at {vocab_path}. Run preprocessing first.")
        self.tokenizer.load(vocab_path)
        
        # Load Model
        self.model = MiniGPT(
            vocab_size=len(self.tokenizer.vocab),
            d_model=self.m_cfg.d_model,
            n_heads=self.m_cfg.n_heads,
            n_layers=self.m_cfg.n_layers,
            d_ff=self.m_cfg.d_ff,
            max_seq_len=self.m_cfg.max_seq_len,
            dropout=0.0 # No dropout during inference
        ).to(self.t_cfg.device)
        
        # Check checkpoints
        base_path = os.path.join(self.t_cfg.checkpoint_dir, "base_model.pt")
        if os.path.exists(base_path):
            self.model.load_state_dict(torch.load(base_path, map_location=self.t_cfg.device))
            print(f"Loaded base model weights from {base_path}")
        else:
            print("Warning: No base model checkpoint found. Running inference with raw weights.")
            
        if self.use_lora:
            # Inject LoRA first to match architecture
            inject_lora(self.model, r=self.t_cfg.lora_r, alpha=self.t_cfg.lora_alpha)
            adapter_path = os.path.join(self.t_cfg.checkpoint_dir, "lora_adapter.pt")
            if os.path.exists(adapter_path):
                lora_weights = torch.load(adapter_path, map_location=self.t_cfg.device)
                load_lora_weights(self.model, lora_weights)
                print(f"Loaded LoRA weights from {adapter_path}")
            else:
                print("Warning: LoRA selected but lora_adapter.pt not found. Running with un-tuned adapters.")
                
        self.model.eval()

    def generate_stream(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_new_tokens: int = 32,
        top_k: int = 50,
        top_p: float = 0.9
    ) -> Generator[Dict, None, None]:
        """
        Generates text token-by-token, yielding token strings and speed statistics.
        """
        # Encode the text
        input_ids, mask = self.tokenizer.encode(prompt, add_special=True)
        input_tensor = torch.tensor([input_ids], dtype=torch.long).to(self.t_cfg.device)
        
        # Track statistics
        start_time = time.time()
        tokens_generated = 0
        
        # Generation loop
        with torch.no_grad():
            for _ in range(max_new_tokens):
                # Ensure input length does not exceed context window
                curr_seq_len = input_tensor.size(1)
                if curr_seq_len >= self.m_cfg.max_seq_len:
                    # Slide context window (keep last max_seq_len - 1 elements)
                    input_tensor = input_tensor[:, -(self.m_cfg.max_seq_len - 1):]
                    
                # Forward pass
                logits, _ = self.model(input_tensor)
                
                # Focus on logits of the last token
                next_token_logits = logits[0, -1, :]
                
                # Apply sampling parameters
                if temperature == 0.0:
                    # Greedy sampling
                    next_token_id = torch.argmax(next_token_logits).item()
                else:
                    # Scale logits by temperature
                    logits_scaled = next_token_logits / temperature
                    
                    # Top-k filtering
                    if top_k > 0:
                        v, _ = torch.topk(logits_scaled, min(top_k, logits_scaled.size(-1)))
                        logits_scaled[logits_scaled < v[-1]] = float("-inf")
                        
                    # Top-p (nucleus) filtering
                    if top_p < 1.0:
                        sorted_logits, sorted_indices = torch.sort(logits_scaled, descending=True)
                        cumulative_probs = torch.cumsum(F.softmax(sorted_logits, dim=-1), dim=-1)
                        
                        # Remove tokens with cumulative probability above the threshold
                        sorted_indices_to_remove = cumulative_probs > top_p
                        # Shift the indices to the right to keep the first token that exceeds top_p
                        sorted_indices_to_remove[..., 1:] = sorted_indices_to_remove[..., :-1].clone()
                        sorted_indices_to_remove[..., 0] = 0
                        
                        indices_to_remove = sorted_indices[sorted_indices_to_remove]
                        logits_scaled[indices_to_remove] = float("-inf")
                        
                    probs = F.softmax(logits_scaled, dim=-1)
                    next_token_id = torch.multinomial(probs, num_samples=1).item()
                    
                # Append to input tensor
                next_token_tensor = torch.tensor([[next_token_id]], dtype=torch.long).to(self.t_cfg.device)
                input_tensor = torch.cat([input_tensor, next_token_tensor], dim=1)
                
                tokens_generated += 1
                
                # Check for EOS token
                if next_token_id == self.tokenizer.vocab["[EOS]"]:
                    break
                    
                # Decode the token
                token_str = self.tokenizer.decode([next_token_id])
                
                # Calculate metrics
                current_time = time.time()
                elapsed = current_time - start_time
                speed = tokens_generated / elapsed if elapsed > 0 else 0.0
                
                yield {
                    "token": token_str,
                    "tokens_sec": speed,
                    "elapsed_sec": elapsed,
                    "total_tokens": tokens_generated
                }

    def generate(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_new_tokens: int = 32,
        top_k: int = 50,
        top_p: float = 0.9
    ) -> str:
        """
        Synchronous wrapper that collects all generated tokens.
        """
        response_tokens = []
        for result in self.generate_stream(
            prompt,
            temperature=temperature,
            max_new_tokens=max_new_tokens,
            top_k=top_k,
            top_p=top_p
        ):
            response_tokens.append(result["token"])
        return "".join(response_tokens)

    def format_prompt(self, history: List[Dict[str, str]], system_prompt: str = None) -> str:
        """
        Formats conversation history into the standard model format.
        """
        formatted = ""
        if system_prompt:
            formatted += f"system: {system_prompt}\n"
            
        for turn in history:
            role = turn.get("role", "user")
            content = turn.get("content", "")
            formatted += f"{role}: {content}\n"
            
        # Append target role prompt
        formatted += "assistant: "
        return formatted
