module paletteops-worker/pkg/reporter

go 1.22

require (
paletteops-worker/pkg/classifier v0.0.0
paletteops-worker/pkg/tokenizer v0.0.0 // indirect
)

replace (
paletteops-worker/pkg/classifier => ../classifier
paletteops-worker/pkg/tokenizer => ../tokenizer
)
