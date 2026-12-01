from django.test import SimpleTestCase

from .models import Exam
from .services import validate_items


class AnswerValidationTests(SimpleTestCase):
    """Javoblarni tekshirish funksiyasi uchun avtomatik testlar."""

    def setUp(self):
        self.exam = Exam(
            title="Test imtihoni",
            questions_count=2,
            max_items=2,
            max_chars=20,
        )

    # TC-01: To'g'ri javobni qabul qilish
    def test_valid_items(self):
        result = validate_items(self.exam, ["Python", "Django"])
        self.assertEqual(result, ["Python", "Django"])

    # TC-02: Javob boshidagi va oxiridagi bo'shliqlarni olib tashlash
    def test_items_are_trimmed(self):
        result = validate_items(self.exam, ["  Ali  ", "  Vali "])
        self.assertEqual(result, ["Ali", "Vali"])

    # TC-03: Bo'sh ro'yxatni qabul qilish
    def test_empty_list_is_valid(self):
        result = validate_items(self.exam, [])
        self.assertEqual(result, [])

    # TC-04: Bo'sh bandlarni natijadan chiqarish
    def test_blank_items_are_removed(self):
        result = validate_items(self.exam, ["Python", "   "])
        self.assertEqual(result, ["Python"])

    # TC-05: Ro'yxat bo'lmagan ma'lumotni rad etish
    def test_non_list_items_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_items(self.exam, "Python")

    # TC-06: Ruxsat etilgan bandlar sonidan oshmaslik
    def test_too_many_items_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_items(self.exam, ["A", "B", "C"])

    # TC-07: Band matn ko'rinishida bo'lishi kerak
    def test_non_string_item_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_items(self.exam, ["Python", 123])

    # TC-08: Belgilar soni cheklovini tekshirish
    def test_too_long_item_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_items(self.exam, ["Bu yigirma belgidan ancha uzun matn"])
