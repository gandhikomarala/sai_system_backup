import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
import json
import os
import sys
import time

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from configs.config import ModelConfig, TrainingConfig
from data.tokenizer import SimpleBPETokenizer
from training.model import MiniGPT
from training.lora import inject_lora, extract_lora_weights, load_lora_weights

class DialogueDataset(Dataset):
    def __init__(self, data_path: str, max_length: int):
        with open(data_path, "r", encoding="utf-8") as f:
            self.data = json.load(f)
        self.max_length = max_length
        
    def __len__(self):
        return len(self.data)
        
    def __getitem__(self, idx):
        item = self.data[idx]
        return {
            "input_ids": torch.tensor(item["input_ids"], dtype=torch.long),
            "attention_mask": torch.tensor(item["attention_mask"], dtype=torch.float)
        }

def log_message(log_file, message):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] {message}"
    print(formatted)
    if log_file:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(formatted + "\n")

def run_training(mode="scratch", epochs=None, lr=None, batch_size=None, lora_r=4, lora_alpha=8, job_id=None):
    # Setup configs
    m_cfg = ModelConfig()
    t_cfg = TrainingConfig()
    
    epochs = epochs if epochs is not None else t_cfg.epochs
    lr = lr if lr is not None else t_cfg.learning_rate
    batch_size = batch_size if batch_size is not None else t_cfg.batch_size
    
    # Paths setup
    os.makedirs(t_cfg.checkpoint_dir, exist_ok=True)
    os.makedirs(t_cfg.logs_dir, exist_ok=True)
    
    log_file = os.path.join(t_cfg.logs_dir, "training.log")
    metrics_file = os.path.join(t_cfg.logs_dir, "training_metrics.json")
    
    log_message(log_file, f"Starting training session. Job ID: {job_id}, Mode: {mode}")
    log_message(log_file, f"Hyperparameters: Epochs={epochs}, LR={lr}, Batch Size={batch_size}, Device={t_cfg.device}")
    
    # Load tokenizer
    tokenizer = SimpleBPETokenizer()
    vocab_path = os.path.join(t_cfg.data_dir, "vocab.json")
    if not os.path.exists(vocab_path):
        log_message(log_file, "Error: Tokenizer vocab.json not found. Run preprocessing first.")
        return False
        
    tokenizer.load(vocab_path)
    pad_id = tokenizer.vocab["[PAD]"]
    
    # Initialize Model
    model = MiniGPT(
        vocab_size=len(tokenizer.vocab),
        d_model=m_cfg.d_model,
        n_heads=m_cfg.n_heads,
        n_layers=m_cfg.n_layers,
        d_ff=m_cfg.d_ff,
        max_seq_len=m_cfg.max_seq_len,
        dropout=m_cfg.dropout
    ).to(t_cfg.device)
    
    # Load existing base checkpoint if available and we are fine-tuning
    base_model_path = os.path.join(t_cfg.checkpoint_dir, "base_model.pt")
    if mode == "lora":
        if os.path.exists(base_model_path):
            log_message(log_file, f"Loading pre-trained base model from {base_model_path}")
            model.load_state_dict(torch.load(base_model_path, map_location=t_cfg.device))
        else:
            log_message(log_file, f"Warning: Pre-trained base model not found at {base_model_path}. Starting LoRA from scratch weights.")
            
        # Inject LoRA parameters
        inject_lora(model, r=lora_r, alpha=lora_alpha)
    else:
        # Scratch mode: standard training of all weights
        log_message(log_file, "Training base model from scratch. All parameters trainable.")
        
    # Setup Datasets and Dataloaders
    train_path = os.path.join(t_cfg.data_dir, "train.json")
    val_path = os.path.join(t_cfg.data_dir, "validation.json")
    
    if not os.path.exists(train_path) or not os.path.exists(val_path):
        log_message(log_file, "Error: Split datasets not found. Run preprocessing first.")
        return False
        
    train_dataset = DialogueDataset(train_path, m_cfg.max_seq_len)
    val_dataset = DialogueDataset(val_path, m_cfg.max_seq_len)
    
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False)
    
    # Optimizer (filter trainable parameters only)
    trainable_params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(trainable_params, lr=lr)
    
    # Tracking metrics
    epoch_metrics = []
    
    # Training Loop
    start_time = time.time()
    for epoch in range(1, epochs + 1):
        model.train()
        total_train_loss = 0
        
        for batch_idx, batch in enumerate(train_loader):
            input_ids = batch["input_ids"].to(t_cfg.device)
            attention_mask = batch["attention_mask"].to(t_cfg.device)
            
            # Autoregressive shifting
            # Inputs: token [0 ... T-1]
            # Targets: token [1 ... T]
            x_inputs = input_ids[:, :-1]
            y_targets = input_ids[:, 1:].clone()
            mask_inputs = attention_mask[:, :-1]
            
            # Mask out loss computation for padding tokens
            y_targets[y_targets == pad_id] = -100
            
            optimizer.zero_grad()
            logits, loss = model(x_inputs, attention_mask=mask_inputs, targets=y_targets)
            
            loss.backward()
            optimizer.step()
            
            total_train_loss += loss.item()
            
        avg_train_loss = total_train_loss / len(train_loader)
        
        # Validation Loop
        model.eval()
        total_val_loss = 0
        with torch.no_grad():
            for batch in val_loader:
                input_ids = batch["input_ids"].to(t_cfg.device)
                attention_mask = batch["attention_mask"].to(t_cfg.device)
                
                x_inputs = input_ids[:, :-1]
                y_targets = input_ids[:, 1:].clone()
                mask_inputs = attention_mask[:, :-1]
                
                y_targets[y_targets == pad_id] = -100
                
                logits, loss = model(x_inputs, attention_mask=mask_inputs, targets=y_targets)
                total_val_loss += loss.item()
                
        avg_val_loss = total_val_loss / len(val_loader) if len(val_loader) > 0 else 0
        
        elapsed = time.time() - start_time
        epoch_msg = f"Epoch {epoch:02d}/{epochs:02d} | Train Loss: {avg_train_loss:.4f} | Val Loss: {avg_val_loss:.4f} | Elapsed: {elapsed:.1f}s"
        log_message(log_file, epoch_msg)
        
        if job_id:
            try:
                import api.database as db
                progress_val = min(99, int((epoch / epochs) * 90) + 10)
                db.update_job_status(job_id, "running", progress=progress_val, logs_append=epoch_msg)
            except Exception as db_err:
                print(f"Failed to update database status for job: {db_err}")
        
        # Save metrics record
        epoch_metrics.append({
            "epoch": epoch,
            "train_loss": avg_train_loss,
            "val_loss": avg_val_loss,
            "time_elapsed": elapsed
        })
        
        # Write metrics to file in real-time
        with open(metrics_file, "w", encoding="utf-8") as f:
            json.dump({
                "job_id": job_id,
                "mode": mode,
                "epochs": epochs,
                "learning_rate": lr,
                "batch_size": batch_size,
                "history": epoch_metrics
            }, f, indent=2)
            
    # Save checkpoints
    if mode == "lora":
        # Save adapter weights separately
        lora_weights = extract_lora_weights(model)
        adapter_path = os.path.join(t_cfg.checkpoint_dir, "lora_adapter.pt")
        torch.save(lora_weights, adapter_path)
        log_message(log_file, f"Saved LoRA adapter weights separately to {adapter_path}")
    else:
        # Save full base model
        torch.save(model.state_dict(), base_model_path)
        log_message(log_file, f"Saved trained base model to {base_model_path}")
        
    total_time = time.time() - start_time
    log_message(log_file, f"Training complete in {total_time:.2f} seconds.")
    return True

if __name__ == "__main__":
    # Test execution
    run_training(mode="scratch", epochs=150, lr=1e-3, batch_size=4)
