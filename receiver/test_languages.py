import re
from pathlib import Path
from string import Formatter
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import languages


class LanguageTest(unittest.TestCase):
    def test_choice_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(languages, 'PREFERENCE', Path(tmp)/'settings'/'language'), \
             patch.object(languages, 'choice', "system"), \
             patch.object(languages, 'active', "en"), \
             patch.object(languages, 'system_language', return_value="zh"):
            self.assertEqual(languages.saved_language(), "system")
            for code, display in (("ja","言語"),("en","Language"),("zh","语言"),("system","语言")):
                languages.select(code)
                self.assertEqual(languages.tr("language"), display)
                self.assertEqual(languages.saved_language(), code)
            with patch.object(sys, 'argv', ['touchmic', '--language','ja']):
                languages.parser("linux_description")
                self.assertEqual(languages.tr("language"),"言語")
                self.assertEqual(languages.saved_language(),"system")
            with self.assertRaises(ValueError):
                languages.select("unknown")

    def test_translation_keys_and_formats(self):
        for key, translations in languages.MESSAGES.items():
            self.assertEqual(len(translations), 3, key)
            self.assertTrue(all(translations), key)
            fields = [sorted(n for _,n,_,_ in Formatter().parse(text) if n)
                      for text in translations]
            self.assertEqual(fields[0],fields[1],key)
            self.assertEqual(fields[0],fields[2],key)

    def test_android_and_mac_coverage(self):
        receiver = Path(__file__).resolve().parent
        res = receiver.parent/'app/src/main/res'
        android = []
        mac = []
        for language, folder in (("en","values"),("ja","values-ja"),("zh-Hans","values-zh")):
            tree = ET.parse(res/folder/'strings.xml')
            android.append({node.get('name'):sorted(re.findall(r'%\d+\$s',node.text)) for node in tree.getroot()})
            strings = (receiver/'mac'/(language+'.lproj')/'Localizable.strings').read_text()
            mac.append({key:value.count('%@') for key,value in re.findall(r'^"(.+?)" = "(.+)";',strings,re.M)})
        for tables in (android, mac):
            self.assertTrue(tables[0])
            self.assertEqual(tables[0],tables[1])
            self.assertEqual(tables[0],tables[2])


if __name__ == "__main__":
    unittest.main()
