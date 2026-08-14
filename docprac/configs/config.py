import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

class ModelConfig:
    # Model architecture configurations
    vocab_size = 512       # Trained BPE vocabulary size
    max_seq_len = 64      # Maximum context window (sequence length)
    d_model = 128         # Embedding / Hidden dimension
    n_heads = 4           # Attention heads
    n_layers = 4          # Transformer block layers
    d_ff = 512            # Feedforward network hidden dimension
    dropout = 0.1         # Dropout probability

class TrainingConfig:
    # Hyperparameters for training/fine-tuning
    batch_size = 4
    learning_rate = 5e-4
    epochs = 20
    validation_split = 0.2
    
    # LoRA parameters
    lora_r = 4            # Low-rank dimension (r)
    lora_alpha = 8        # Scaling factor alpha
    
    # Devices and paths
    device = "cpu"        # CPU-only implementation for portability
    checkpoint_dir = os.getenv("MODEL_DIR", "./models")
    logs_dir = os.getenv("LOGS_DIR", "./logs")
    data_dir = os.getenv("DATA_DIR", "./data")

class DatabaseConfig:
    database_url = os.getenv("DATABASE_URL", "sqlite:///./mini_llm.db")
    jwt_secret = os.getenv("JWT_SECRET", "default_secret_key_change_in_production")
    jwt_expiration_minutes = 60
