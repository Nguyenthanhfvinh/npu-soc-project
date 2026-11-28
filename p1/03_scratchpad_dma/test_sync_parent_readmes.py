"""Regression tests for README table precedence, stale prose and next-step links."""
import unittest

from sync_parent_readmes import STATUS, rewrite


class ReadmeSyncTests(unittest.TestCase):
    def test_next_step_in_table_updates_status_without_changing_link(self):
        row = ('| [P1-03](03_scratchpad_dma/README.md) | Scratchpad Memory & DMA Architecture '
               '| Bước tiếp theo; chưa triển khai |\n')
        updated, changed = rewrite(row)
        self.assertTrue(changed)
        self.assertEqual(updated, row.replace('Bước tiếp theo; chưa triển khai', STATUS))

    def test_root_table_preserves_other_phase(self):
        row = '| [P1-03](p1/03_scratchpad_dma/README.md) | DMA | Chưa triển khai |\n'
        other = '| [P1-04](p1/04_control_csr_integration/README.md) | CSR | Chưa triển khai |\n'
        updated, _ = rewrite(row + other)
        self.assertEqual(updated, row.replace('Chưa triển khai', STATUS) + other)

    def test_overview_range_preserves_surrounding_content(self):
        paragraph = ('P1-02 đã có HAS R1; P1-03 đến P1-05 hiện chỉ có README định hướng. '
                     'AXI DMA vẫn chưa kiểm chứng.\n')
        updated, _ = rewrite(paragraph)
        self.assertIn(paragraph.replace('P1-03 đến', 'P1-04 đến'), updated)
        self.assertNotIn('P1-03 đến P1-05', updated)

    def test_next_step_link_updates_label_and_destination(self):
        updated, _ = rewrite('Next: [P1-03](p1/03_scratchpad_dma/README.md)\n')
        self.assertTrue(updated.startswith(
            'Next: [P1-04 — CSR, Controller & Interrupt](p1/04_control_csr_integration/README.md)\n'))

    def test_plain_next_step_updates_target(self):
        updated, _ = rewrite('Tiếp theo: P1-03 — Scratchpad & DMA\n')
        self.assertTrue(updated.startswith('Tiếp theo: P1-04 — CSR, Controller & Interrupt\n'))

    def test_unrecognized_link_is_preserved(self):
        link = 'Next: [P1-03](custom-location.md)\n'
        updated, _ = rewrite(link)
        self.assertTrue(updated.startswith(link))

    def test_code_blocks_remain_unchanged(self):
        code = '```text\nNext: P1-03\n| P1-03 | DMA | Chưa triển khai |\n```\n'
        updated, _ = rewrite(code)
        self.assertTrue(updated.startswith(code))

    def test_idempotent_and_no_duplicate_status_footer(self):
        original = ('| P1-03 | DMA | Bước tiếp theo; chưa triển khai |\n'
                    'P1-03 đến P1-05 hiện chỉ có README định hướng.\n')
        first, _ = rewrite(original)
        second, changed = rewrite(first)
        self.assertFalse(changed)
        self.assertEqual(first, second)
        self.assertNotIn('<!-- P1-03-R1-STATUS -->', first)

    def test_crlf_line_endings_preserved(self):
        original = '| P1-03 | DMA | Chưa triển khai |\r\n'
        updated, _ = rewrite(original)
        self.assertEqual(updated, '| P1-03 | DMA | ' + STATUS + ' |\r\n')


if __name__ == '__main__':
    unittest.main(verbosity=2)
