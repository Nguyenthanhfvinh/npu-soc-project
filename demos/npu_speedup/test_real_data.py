"""Negative controls: forged operand hashes must not pass as real MNIST data."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from check_results import check, sha

SOURCE=None


class RealDataTests(unittest.TestCase):
    def forged_operand(self, filename, expected_error):
        with tempfile.TemporaryDirectory(prefix='npu_real_data_') as temp:
            folder=Path(temp)/'gemm'
            shutil.copytree(SOURCE,folder)
            relative='m1_n100_k784/'+filename
            path=folder/relative
            value=bytearray(path.read_bytes())
            value[0]^=1
            path.write_bytes(value)
            record=json.loads((folder/'results.json').read_text())
            # Update the forged hash too: reject the data itself, beyond checksums.
            record['artifacts_sha256'][relative]=sha(path)
            (folder/'results.json').write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError,expected_error):
                check(folder)

    def test_fake_image_with_updated_hash_is_rejected(self):
        self.forged_operand('a.bin','not an actual stored MNIST image')

    def test_fake_weights_with_updated_hash_are_rejected(self):
        self.forged_operand('b.bin','Real MNIST operand binding mismatch')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args,remaining=parser.parse_known_args()
    SOURCE=args.out
    unittest.main(argv=['test_real_data.py',*remaining],verbosity=2)
