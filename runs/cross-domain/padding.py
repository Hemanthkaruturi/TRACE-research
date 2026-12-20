"""Padding share of the T013 GPU embedding, simulated on CPU: same units, same tokenizer
settings (cap 272, padding to the longest in each batch), same order, batch 64."""
import sys
import numpy as np
from tokenizers import Tokenizer




from core.retrieval.context import title_frame
from core.retrieval.corpus import table_units
from config.scale_sources import QWEN_EMBED
from config.sources import ENCODER
from confirmation_track import _base_domain
from connectors.corpus.annotation_runner import CACHE
from connectors.corpus.releases import fetch

raw = Tokenizer.from_file(str(fetch(ENCODER, ENCODER.assets[0], CACHE)))
raw.no_padding(); raw.no_truncation()
offsets = lambda text: raw.encode(text, add_special_tokens=False).offsets
qwen = Tokenizer.from_file(str(fetch(QWEN_EMBED, "tokenizer.json", CACHE)))
qwen.no_padding(); qwen.enable_truncation(max_length=272)
for name in sys.argv[1:]:
    domain, _ = _base_domain(name, "original")
    units = table_units(domain.documents, domain.blocks, offsets, frame=title_frame)
    texts = [u.index_text for u in units]
    lengths = np.array([len(e.ids) for e in qwen.encode_batch(texts)])
    counted = sum(u.tokens for u in units)
    for batch in (64, 16):
        padded = sum(lengths[i:i + batch].max() * len(lengths[i:i + batch]) for i in range(0, len(lengths), batch))
        s = np.sort(lengths)
        bucketed = sum(s[i:i + batch].max() * len(s[i:i + batch]) for i in range(0, len(s), batch))
        print(f"{name}: units {len(units)}, batch {batch}: real {lengths.sum():,} padded {padded:,} "
              f"padding share {1 - lengths.sum() / padded:.1%}; sorted by length {1 - lengths.sum() / bucketed:.1%}; "
              f"real tokens per batch {lengths.sum() / -(-len(lengths) // batch):.0f}")
    print(f"{name}: tokens counted for cost {counted:,}; encoded after the 272 cap {lengths.sum():,} "
          f"({lengths.sum() / counted:.1%}); units over the cap {(lengths >= 272).mean():.1%}; "
          f"median length {np.median(lengths):.0f}")
