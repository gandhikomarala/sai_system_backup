import torch
import json
import os
import sys
import math
import time

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from configs.config import ModelConfig, TrainingConfig
from data.tokenizer import SimpleBPETokenizer
from training.model import MiniGPT
from training.train import DialogueDataset
from training.lora import inject_lora, load_lora_weights
from inference.engine import InferenceEngine

def run_evaluation():
    m_cfg = ModelConfig()
    t_cfg = TrainingConfig()
    
    print("Initializing Model Evaluation...")
    
    # Load tokenizer
    tokenizer = SimpleBPETokenizer()
    vocab_path = os.path.join(t_cfg.data_dir, "vocab.json")
    if not os.path.exists(vocab_path):
        print("Error: vocab.json not found. Train tokenizer first.")
        return
    tokenizer.load(vocab_path)
    pad_id = tokenizer.vocab["[PAD]"]
    
    # Load Validation Dataset
    val_path = os.path.join(t_cfg.data_dir, "validation.json")
    if not os.path.exists(val_path):
        print("Error: validation.json dataset not found. Run preprocessing first.")
        return
        
    val_dataset = DialogueDataset(val_path, m_cfg.max_seq_len)
    val_loader = torch.utils.data.DataLoader(val_dataset, batch_size=2, shuffle=False)
    
    # Checkpoints
    base_model_path = os.path.join(t_cfg.checkpoint_dir, "base_model.pt")
    adapter_path = os.path.join(t_cfg.checkpoint_dir, "lora_adapter.pt")
    
    if not os.path.exists(base_model_path):
        print(f"Error: Base model checkpoint not found at {base_model_path}. Run training first.")
        return
        
    # Evaluate Base Model
    print("Evaluating Base Model...")
    base_model = MiniGPT(
        vocab_size=len(tokenizer.vocab),
        d_model=m_cfg.d_model,
        n_heads=m_cfg.n_heads,
        n_layers=m_cfg.n_layers,
        d_ff=m_cfg.d_ff,
        max_seq_len=m_cfg.max_seq_len,
        dropout=0.0
    ).to(t_cfg.device)
    base_model.load_state_dict(torch.load(base_model_path, map_location=t_cfg.device))
    base_model.eval()
    
    base_val_loss = 0.0
    with torch.no_grad():
        for batch in val_loader:
            input_ids = batch["input_ids"].to(t_cfg.device)
            attention_mask = batch["attention_mask"].to(t_cfg.device)
            
            x_inputs = input_ids[:, :-1]
            y_targets = input_ids[:, 1:].clone()
            mask_inputs = attention_mask[:, :-1]
            
            y_targets[y_targets == pad_id] = -100
            
            logits, loss = base_model(x_inputs, attention_mask=mask_inputs, targets=y_targets)
            base_val_loss += loss.item()
            
    avg_base_val_loss = base_val_loss / len(val_loader) if len(val_loader) > 0 else 0
    base_ppl = math.exp(avg_base_val_loss) if avg_base_val_loss < 50 else float("inf")
    
    print(f"Base Model Val Loss: {avg_base_val_loss:.4f} | Perplexity: {base_ppl:.2f}")
    
    # Evaluate LoRA Model
    avg_lora_val_loss = 0.0
    lora_ppl = 0.0
    has_lora = False
    
    if os.path.exists(adapter_path):
        print("Evaluating LoRA Model...")
        lora_model = MiniGPT(
            vocab_size=len(tokenizer.vocab),
            d_model=m_cfg.d_model,
            n_heads=m_cfg.n_heads,
            n_layers=m_cfg.n_layers,
            d_ff=m_cfg.d_ff,
            max_seq_len=m_cfg.max_seq_len,
            dropout=0.0
        ).to(t_cfg.device)
        lora_model.load_state_dict(torch.load(base_model_path, map_location=t_cfg.device))
        
        # Inject and load weights
        inject_lora(lora_model, r=t_cfg.lora_r, alpha=t_cfg.lora_alpha)
        lora_weights = torch.load(adapter_path, map_location=t_cfg.device)
        load_lora_weights(lora_model, lora_weights)
        lora_model.eval()
        
        lora_val_loss = 0.0
        with torch.no_grad():
            for batch in val_loader:
                input_ids = batch["input_ids"].to(t_cfg.device)
                attention_mask = batch["attention_mask"].to(t_cfg.device)
                
                x_inputs = input_ids[:, :-1]
                y_targets = input_ids[:, 1:].clone()
                mask_inputs = attention_mask[:, :-1]
                
                y_targets[y_targets == pad_id] = -100
                
                logits, loss = lora_model(x_inputs, attention_mask=mask_inputs, targets=y_targets)
                lora_val_loss += loss.item()
                
        avg_lora_val_loss = lora_val_loss / len(val_loader) if len(val_loader) > 0 else 0
        lora_ppl = math.exp(avg_lora_val_loss) if avg_lora_val_loss < 50 else float("inf")
        has_lora = True
        print(f"LoRA Model Val Loss: {avg_lora_val_loss:.4f} | Perplexity: {lora_ppl:.2f}")
    else:
        print("LoRA adapter not found. Skipping LoRA validation calculations.")
        
    # Before vs After Completion Comparison
    test_prompts = [
        "what is docker?",
        "what is volume in docker?",
        "who are you?"
    ]
    
    comparisons = []
    engine_base = InferenceEngine(use_lora=False)
    engine_lora = InferenceEngine(use_lora=True) if has_lora else None
    
    print("\n--- Model Completion Benchmarks ---")
    for prompt in test_prompts:
        print(f"\nPrompt: '{prompt}'")
        
        # Base completion
        formatted_prompt = f"user: {prompt}\nassistant: "
        
        t0 = time.time()
        base_resp = engine_base.generate(formatted_prompt, temperature=0.3, max_new_tokens=24)
        base_time = time.time() - t0
        base_speed = len(base_resp.split()) / base_time if base_time > 0 else 0
        print(f"Base Model Response: {base_resp} (Speed: {base_speed:.1f} words/sec)")
        
        # LoRA completion
        lora_resp = ""
        lora_speed = 0.0
        if engine_lora:
            t0 = time.time()
            lora_resp = engine_lora.generate(formatted_prompt, temperature=0.3, max_new_tokens=24)
            lora_time = time.time() - t0
            lora_speed = len(lora_resp.split()) / lora_time if lora_time > 0 else 0
            print(f"LoRA Model Response: {lora_resp} (Speed: {lora_speed:.1f} words/sec)")
            
        comparisons.append({
            "prompt": prompt,
            "base_response": base_resp,
            "base_speed_wps": base_speed,
            "lora_response": lora_resp,
            "lora_speed_wps": lora_speed
        })
        
    # Save evaluation results
    eval_results = {
        "base_val_loss": avg_base_val_loss,
        "base_perplexity": base_ppl,
        "lora_val_loss": avg_lora_val_loss if has_lora else None,
        "lora_perplexity": lora_ppl if has_lora else None,
        "comparisons": comparisons
    }
    
    eval_path = os.path.join(t_cfg.logs_dir, "evaluation_results.json")
    with open(eval_path, "w", encoding="utf-8") as f:
        json.dump(eval_results, f, indent=2, ensure_ascii=False)
        
    print(f"\nEvaluation complete. Results saved to {eval_path}")

if __name__ == "__main__":
    run_evaluation()
