package prismserve.admission

import future.keywords.in

# -----------------
# Data contracts
# -----------------
# Input (from worker one-shot requests):
# {
#   "req": {
#     "spec": {
#       "model_id": "org/model",
#       "container": {
#         "image": "...",
#         "digest": "sha256:...",
#         "labels": {"key":"value"},
#         "attestation": {
#           "openssl": {"status": "valid"|"invalid"|"unknown", "serial": "...", "issuer": "..."}
#         }
#       }
#     },
#     "hf": {
#       "metadata": {
#         "private": false,
#         "pipeline_tag": "text-generation",
#         "cardData": {"license": "mit"}
#       }
#     }
#   }
# }
#
# In this kata, we require:
# - OpenSSL attestation status == "valid"
# - Spec container has digest and image
# - Model metadata exists and pipeline_tag matches expected set
# - Model is not private

default allow = false

required_pipeline_tags = {
  "text-generation",
  "text2text-generation",
  "conversational",
  "text-classification",
}

# Attestation check
attestation_valid contains result if {
  result := input.req.spec.container.attestation.openssl.status
  result == "valid"
}

# Basic spec hygiene
spec_hygienic if {
  not input.req.spec.container.image == ""
  not input.req.spec.container.digest == ""
}

# Metadata check (must be supplied by worker; worker will fetch live or offline)
metadata_present if {
  input.req.hf.metadata != null
}

metadata_ok if {
  metadata_present
  not input.req.hf.metadata.private

  tag := input.req.hf.metadata.pipeline_tag
  required_pipeline_tags[tag]

  # license field existence
  input.req.hf.metadata.cardData.license != ""
}

allow if {
  attestation_valid["valid"]
  spec_hygienic
  metadata_ok
}

deny_reason contains msg if {
  not attestation_valid["valid"]
  msg := "invalid_openssl_attestation"
}

deny_reason contains msg if {
  not spec_hygienic
  msg := "incomplete_container_spec"
}

deny_reason contains msg if {
  not metadata_ok
  msg := "missing_or_inadequate_hf_metadata"
}

