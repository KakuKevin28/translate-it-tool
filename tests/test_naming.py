"""命名规范化的单元测试：python -m unittest discover -s tests -v"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from translate_it import naming  # noqa: E402


class TestSplit(unittest.TestCase):
    def test_split_words_mixed(self):
        self.assertEqual(naming.split_words("User login_page/v2"), ["User", "login", "page", "v2"])

    def test_split_camel(self):
        self.assertEqual(naming.split_words("userLoginPage"), ["user", "Login", "Page"])

    def test_split_ext_plain(self):
        self.assertEqual(naming.split_ext("report.txt"), ("report", ".txt"))

    def test_split_ext_hidden(self):
        self.assertEqual(naming.split_ext(".gitignore"), (".gitignore", ""))

    def test_split_ext_double(self):
        self.assertEqual(naming.split_ext("archive.tar.gz"), ("archive", ".tar.gz"))


class TestNormalize(unittest.TestCase):
    def test_kebab_basic(self):
        self.assertEqual(naming.normalize("User login page"), "user-login-page")

    def test_kebab_drops_article(self):
        self.assertEqual(naming.normalize("The quick brown fox"), "quick-brown-fox")

    def test_kebab_keeps_to(self):
        # to-do 这类词不能被"去虚词"毁掉
        self.assertEqual(naming.normalize("to do list"), "to-do-list")

    def test_snake(self):
        self.assertEqual(naming.normalize("User Login Page", "snake"), "user_login_page")

    def test_pascal(self):
        self.assertEqual(naming.normalize("user login page", "pascal"), "UserLoginPage")

    def test_punctuation_collapsed(self):
        self.assertEqual(naming.normalize("User,, __login--page!!"), "user-login-page")

    def test_leading_digit_gets_prefix(self):
        self.assertEqual(naming.normalize("2024 report"), "n-2024-report")

    def test_truncate_on_word_boundary(self):
        long_text = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda"
        name = naming.normalize(long_text)
        self.assertLessEqual(len(name), naming.MAX_LEN)
        self.assertFalse(name.endswith("-"))
        self.assertTrue(name.startswith("alpha-beta"))

    def test_single_huge_word_truncated(self):
        name = naming.normalize("a" * 120)
        self.assertEqual(len(name), naming.MAX_LEN)

    def test_no_letters_raises(self):
        with self.assertRaises(ValueError):
            naming.normalize("，。！？")

    def test_bad_style_raises(self):
        with self.assertRaises(ValueError):
            naming.normalize("hello world", "camel")

    def test_idempotent(self):
        once = naming.normalize("User login page")
        self.assertEqual(naming.normalize(once), once)


class TestFilename(unittest.TestCase):
    def test_keep_ext(self):
        self.assertEqual(naming.normalize_filename("Login Page.txt"), "login-page.txt")

    def test_keep_hidden(self):
        self.assertEqual(naming.normalize_filename(".Env Local"), ".env-local")

    def test_keep_tar_gz(self):
        self.assertEqual(naming.normalize_filename("Data Backup.tar.gz"), "data-backup.tar.gz")


class TestDetect(unittest.TestCase):
    def test_has_chinese(self):
        self.assertTrue(naming.has_chinese("用户登录"))
        self.assertFalse(naming.has_chinese("user login"))

    def test_looks_english(self):
        self.assertTrue(naming.looks_english("user login page"))
        self.assertFalse(naming.looks_english("用户 login"))
        self.assertFalse(naming.looks_english("   "))


if __name__ == "__main__":
    unittest.main()