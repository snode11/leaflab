LABELS = ("early_blight", "late_blight", "leaf_mold")


def factory(calls):
    import torch
    from experiments.leaf_reference.qwen8_runtime import Qwen8Runtime
    def create(snapshot, *, trainable, seed):
        calls.append(trainable)
        model = torch.nn.Module()
        model.register_parameter("base", torch.nn.Parameter(torch.ones(2), requires_grad=False))
        model.register_parameter("adapter", torch.nn.Parameter(torch.zeros(3), requires_grad=trainable))
        runtime = Qwen8Runtime(model, None, trainable_names=("adapter",) if trainable else ())
        runtime.loss = lambda image, answer: torch.nn.functional.cross_entropy(model.adapter[None],
                                                             torch.tensor([LABELS.index(answer)]))
        runtime.generate = lambda image: LABELS[max(0, min(2, image.getpixel((0, 0))[0] // 20 - 1))]
        return runtime
    return create
