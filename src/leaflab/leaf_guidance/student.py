"""Trainable regional/reference student; no pretrained backbone or image IO."""
import torch
from torch import nn
from torch.nn import functional as F


class GuidedStudent(nn.Module):
    def __init__(self,token_dim,context_dim):
        super().__init__()
        self.regions=nn.Sequential(nn.Linear(token_dim,48),nn.ReLU(),nn.Linear(48,32),nn.ReLU())
        self.attention=nn.Linear(32,1)
        self.auxiliary=nn.Linear(32,3)
        self.error=nn.Sequential(nn.Linear(32+context_dim,32),nn.ReLU(),nn.Linear(32,1))

    def forward(self,tokens,context):
        hidden=self.regions(tokens)
        attention=self.attention(hidden).squeeze(-1).softmax(dim=1)
        pooled=(hidden*attention[:,:,None]).sum(dim=1)
        return (self.error(torch.cat((pooled,context),dim=1)).squeeze(-1),
                self.auxiliary(hidden).sigmoid(),attention)


def losses(error_logits,error_labels,auxiliary,targets,mask,weight):
    error=F.binary_cross_entropy_with_logits(error_logits,error_labels)
    auxiliary_loss=((auxiliary-targets).square()*mask).sum()/mask.sum().clamp(min=1)
    return error+weight*auxiliary_loss,auxiliary_loss
