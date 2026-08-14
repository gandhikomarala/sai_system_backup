module paletteops-worker

go 1.22

require (
	paletteops-worker/pkg/classifier v0.0.0
	paletteops-worker/pkg/reporter v0.0.0
	paletteops-worker/pkg/tokenizer v0.0.0
)

replace (
	paletteops-worker/pkg/classifier => ./pkg/classifier
	paletteops-worker/pkg/reporter => ./pkg/reporter
	paletteops-worker/pkg/tokenizer => ./pkg/tokenizer
)
