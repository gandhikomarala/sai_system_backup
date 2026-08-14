import torch
import torch.nn as nn
import math
from typing import Dict

class LoRALinear(nn.Module):
    def __init__(self, original_linear: nn.Linear, r: int = 4, alpha: int = 8):
        super().__init__()
        self.original_linear = original_linear
        self.r = r
        self.alpha = alpha
        self.scaling = alpha / r
        
        in_features = original_linear.in_features
        out_features = original_linear.out_features
        
        # Freeze original weights
        for p in self.original_linear.parameters():
            p.requires_grad = False
            
        # Create LoRA matrices A and B
        # A is initialized with Kaiming uniform (standard)
        # B is initialized with zeros so the adapter starts out doing nothing
        self.lora_A = nn.Parameter(torch.zeros(r, in_features))
        self.lora_B = nn.Parameter(torch.zeros(out_features, r))
        
        self.reset_parameters()

    def reset_parameters(self):
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))
        nn.init.zeros_(self.lora_B)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # Original forward pass
        original_out = self.original_linear(x)
        
        # LoRA forward pass: (x @ A^T @ B^T) * scaling
        # x is (B, T, in_features)
        # A.t() is (in_features, r) -> x @ A.t() is (B, T, r)
        # B.t() is (r, out_features) -> (x @ A.t()) @ B.t() is (B, T, out_features)
        lora_out = (x @ self.lora_A.t() @ self.lora_B.t()) * self.scaling
        
        return original_out + lora_out

def inject_lora(model: nn.Module, r: int = 4, alpha: int = 8):
    """
    Finds and replaces attention projection layers (q_proj, k_proj, v_proj)
    with LoRALinear wrappers. Freezes all non-LoRA parameters.
    """
    # 1. Freeze all parameters first
    for name, param in model.named_parameters():
        param.requires_grad = False
        
    # 2. Find CausalSelfAttention modules and replace projections
    for name, module in model.named_modules():
        if module.__class__.__name__ == "CausalSelfAttention":
            # Wrap q_proj
            if isinstance(module.q_proj, nn.Linear):
                module.q_proj = LoRALinear(module.q_proj, r=r, alpha=alpha)
            # Wrap k_proj
            if isinstance(module.k_proj, nn.Linear):
                module.k_proj = LoRALinear(module.k_proj, r=r, alpha=alpha)
            # Wrap v_proj
            if isinstance(module.v_proj, nn.Linear):
                module.v_proj = LoRALinear(module.v_proj, r=r, alpha=alpha)
                
    # 3. Double check and enable gradients only for LoRA parameters
    num_trainable = 0
    num_frozen = 0
    for name, param in model.named_parameters():
        if "lora_" in name:
            param.requires_grad = True
            num_trainable += param.numel()
        else:
            num_frozen += param.numel()
            
    print(f"LoRA injection complete:")
    print(f"  - Trainable parameters (LoRA): {num_trainable:,}")
    print(f"  - Frozen parameters (Base): {num_frozen:,}")
    print(f"  - PEFT Parameter Ratio: {100 * num_trainable / (num_trainable + num_frozen):.4f}%")

def extract_lora_weights(model: nn.Module) -> Dict[str, torch.Tensor]:
    """
    Extracts only the LoRA weights state dict.
    """
    state_dict = model.state_dict()
    lora_weights = {}
    for k, v in state_dict.items():
        if "lora_" in k:
            lora_weights[k] = v.clone()
    return lora_weights

def load_lora_weights(model: nn.Module, lora_weights: Dict[str, torch.Tensor]):
    """
    Loads LoRA weights into the injected model.
    """
    model_state = model.state_dict()
    # Check that keys match
    for k in lora_weights.keys():
        if k not in model_state:
            raise KeyError(f"Key {k} from adapter is not present in model. Ensure LoRA has been injected.")
    
    # Load state dict with strict=False to bypass base weights,
    # since we only update the LoRA adapter parameters
    model.load_state_dict(lora_weights, strict=False)
    print("LoRA adapter weights loaded successfully.")
