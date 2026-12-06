import unittest
from collections import Counter

from xeron_ai.dataset import INTENTS, TEMPLATES, generate, split_templates

class DatasetTests(unittest.TestCase):
  def test_intents_match_the_api(self) -> None:
    api = ["greet", "thanks", "who", "help", "time", "date", "system_status", "list_tasks", "add_task", "complete_task", "delete_task", "confirm_yes", "confirm_no", "unknown"]

    self.assertEqual(INTENTS, api)
    self.assertEqual(sorted(TEMPLATES), sorted(INTENTS))


  def test_every_intent_ha_templates_in_both_splits(self) -> None:
    for intent in INTENTS:
      train, test = split_templates(intent)
      self.assertGreaterEqual(len(train), 3, intent)
      self.assertGreaterEqual(len(test), 1, intent)


  def test_train_and_test_templates_never_overlap(self) -> None:
    for intent in INTENTS:
      train, test = split_templates(intent)
      self.assertEqual(set(train) & set(test), set(), intent)


  def test_all_templates_format_cleanly(self) -> None:
    for templates in TEMPLATES.values():
      for template in templates:
        template.format(title="x", n=1)


  def test_generation_is_deterministic(self) -> None:
    self.assertEqual(generate("train", 200, 7), generate("train", 200, 7))
    self.assertNotEqual(generate("train", 200, 7), generate("train", 200, 8))

  def test_classes_are_balanced(self) -> None:
    counts = Counter(e.label for e in generate("train", 14 * 10, 1))
    self.assertEqual(set(counts.values()), {10})


  def test_unknown_split_is_rejected(self) -> None:
    with self.assertRaises(ValueError):
      generate("validation", 10, 1)



if __name__ == "__main__":
  unittest.main()