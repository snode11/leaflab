import torch


class TinyExaminer(torch.nn.Module):
    def __init__(self, utility=1.):
        super().__init__()
        self.register_buffer('anchor', torch.zeros(()))
        self.utility = utility
        self.encoded = 0
        self.scorings = 0

    def preview(self, rgb):
        return {'state': torch.zeros(1, 64), 'logits': torch.tensor([[0., 1., 0.]]),
                'tokens': torch.arange(576.).reshape(1, 9, 64)}

    def encode_regions(self, rgb):
        self.encoded += len(rgb)
        return rgb.mean((1, 2, 3))[:, None].expand(-1, 64)

    def update(self, state, pair_features):
        state = state + 1
        return {'state': state, 'logits': torch.stack((state[:, 0],
                    torch.ones(len(state)), torch.zeros(len(state))), dim=1)}

    def score_actions(self, state, tokens, logits):
        self.scorings += 1
        return torch.full((1, 36), self.utility)
