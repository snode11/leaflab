"""Tiny numerical fixtures for pure helpers, never collection admission."""
from experiments.leaf_second_opinion.features import FeatureRow, FEATURE_SETS, feature_vector, learning_targets


def tiny_rows():
    labels = ('early_blight','late_blight','leaf_mold')
    rows = []
    for fold in range(3):
        for i in range(12):
            truth = labels[i % 3]
            specialist = labels[(i + (i % 2)) % 3]
            qwen = truth if i % 4 else labels[(i+1) % 3]
            p = tuple(.8 if label == specialist else .1 for label in labels)
            views = (p,)*5
            rows.append(FeatureRow(f'f{fold}-{i}',fold,'plantvillage' if i%2 else 'plantseg',
                                   f'g{fold}-{i//2}',truth,specialist,qwen,'valid',
                                   tuple(feature_vector(views,views,s) for s in FEATURE_SETS),
                                   learning_targets(truth,specialist,qwen,'valid')))
    return tuple(rows)
