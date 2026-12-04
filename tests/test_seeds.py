"""种子层冒烟测试：登记合规、域映射有效、哈希链可复核。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from domains import registry
from seeds import entry_hash, load_registry


class TestSeeds(unittest.TestCase):
    def setUp(self):
        self.reg = load_registry()

    def test_registry_clean(self):
        problems = self.reg.verify()
        self.assertEqual(problems, [])

    def test_domain_ids_registered(self):
        manifest = registry.load()
        for e in self.reg.entries:
            self.assertTrue(manifest.has_domain(e["domain"]), e["seed_id"])

    def test_unique_ids(self):
        ids = [e["seed_id"] for e in self.reg.entries]
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_entry_has_source(self):
        for e in self.reg.entries:
            src = e["source"]
            self.assertTrue(src.get("repo") or src.get("org"), e["seed_id"])
            self.assertTrue(src.get("report"), e["seed_id"])

    def test_hash_recomputes(self):
        for e in self.reg.entries:
            self.assertEqual(e["statement_hash"], entry_hash(e), e["seed_id"])

    def test_kind_filter(self):
        rules = self.reg.by_kind("rule")
        facts = self.reg.by_kind("fact")
        self.assertTrue(rules and facts)
        self.assertEqual(len(rules) + len(facts), len(self.reg.entries))

    def test_domain_filter(self):
        mi = self.reg.by_domain("model_inference")
        self.assertTrue(mi)
        for e in mi:
            self.assertEqual(e["domain"], "model_inference")


if __name__ == "__main__":
    unittest.main()
