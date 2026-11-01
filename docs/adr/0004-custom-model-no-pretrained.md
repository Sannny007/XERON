# ADR-0004: Custom AI model with random initialization and no pretrained weights

- Status: Accepted
- Date: 2026-11-01

## Context

The project owner wants to build the AI from scratch, learn how it works, and keep the project independent from paid or third-party AI services. Budget is Rs. 0, and the hardware is a laptop with integrated graphics.

## Decision

Write our own tokenizer, vocabulary, model architecture, training pipeline, checkpoint handling, inference and evaluation in Python. PyTorch is used only for tensor operations and training. Weights start from random initialization. No pretrained weights, no third-party AI inference APIs, no Ollama or similar runtimes. Speech and vision technologies are evaluated separately and must respect the same rule.

## Consequences

- The first model will be small and limited. It can be repetitive and weak at reasoning and knowledge.
- Important behaviour relies on deterministic code and approved tools while the model improves (see ADR-0003).
- Training data must be created or collected by us, and it must not contain private data without approval.
- Python 3.14 compatibility with PyTorch must be checked before installation.

## Alternatives considered

- Using a pretrained open model: rejected, it violates the owner's requirement.
- A paid cloud AI API: rejected, it violates the Rs. 0 budget and offline independence.
