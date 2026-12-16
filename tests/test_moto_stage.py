import json
import unittest
from pathlib import Path

from app.pipeline import lexicon, script, stage


class MotoDirectionTests(unittest.TestCase):
    def test_idle_is_not_a_clock(self):
        for text in ('A moto falha na marcha lenta.', 'A resposta é lenta.', 'O motor está lento.'):
            self.assertNotIn('clock', lexicon.objects_in(lexicon.norm(text)))
        self.assertIn('clock', lexicon.objects_in('espere dois minutos'))

    def test_ignition_does_not_replace_church_candles(self):
        self.assertEqual(lexicon.objects_in('vela de ignicao'), ['spark_plug'])
        self.assertIn('spark_plug', lexicon.objects_in('a vela da moto'))
        self.assertIn('spark_plug', lexicon.objects_in('a vela falhou', automotive=True))
        self.assertEqual(lexicon.objects_in('vela na igreja'), ['candle', 'church'])
        self.assertNotIn('gear', lexicon.objects_in('motor frio'))

    def test_manual_action_and_focus_survive_normalization(self):
        raw = {"title": "Teste", "environment": "oficina", "time": "dia", "scenes": [
            {"type": "intro", "label": "Falhou", "narration": "A moto liga e morre.", "focus": "engine",
             "objects": [{"kind": "motorcycle", "spot": "centro", "effect": "engasgar", "color": "padrao"}],
             "shot": "perto", "subtitle": "Vamos olhar", "keywords": ["morre"]},
            {"type": "final", "label": "Fim", "narration": "A moto aquece.", "focus": "conjunto",
             "objects": [{"kind": "motorcycle", "spot": "centro", "effect": "aquecer", "color": "padrao"}],
             "shot": "medio", "subtitle": "Siga o manual", "keywords": ["aquece"]}]}
        plan = stage.direct(script.normalize_script(raw))
        self.assertEqual(plan["scenes"][0]["objects"][0]["effect"], "engasgar")
        self.assertEqual(plan["scenes"][0]["focus"], "engine")
        self.assertEqual(plan["scenes"][1]["objects"][0]["effect"], "aquecer")

    def test_manual_script_preserves_direction_and_locations(self):
        path = Path('data/roteiro-moto.json')
        path = path if path.exists() else Path('/data/roteiro-moto.json')
        if not path.exists():
            self.skipTest('sem data/roteiro-moto.json')
        raw = json.loads(path.read_text())
        data = script.normalize_script(raw)
        plan = stage.direct(data)
        self.assertEqual(plan['environment'], 'oficina')
        self.assertEqual(plan['time'], 'dia')
        self.assertEqual(plan['scenes'][-1]['environment'], 'estrada')
        for original, scene in zip(raw['scenes'], plan['scenes']):
            self.assertEqual([o['kind'] for o in original['objects']], [o['kind'] for o in scene['objects']])
            self.assertIn(scene['shot'], stage.SHOTS)
            self.assertIn(scene['environment'], stage.ENVIRONMENTS)
            self.assertTrue(scene['subtitle'])
            self.assertTrue(scene['keywords'])
            for o in scene['objects']:
                self.assertIn(o['kind'], stage.PROPS)
                self.assertIn(o['spot'], stage.SPOTS)
                self.assertIn(o['effect'], stage.EFFECTS)


    def test_automatic_direction_animates_the_bike(self):
        n = lexicon.norm
        self.assertEqual(lexicon.moto_effect_in(n('O afogador fecha a passagem do ar.'))[0], 'enriquecer')
        self.assertEqual(lexicon.moto_effect_in(n('Na injeção eletrônica, o sensor ajusta.'))[0], 'injetar')
        self.assertEqual(lexicon.moto_effect_in(n('A moto fria engasga.'), avoid='engasgar')[0], 'frio')
        self.assertIsNone(lexicon.moto_effect_in(n('O freio e a corrente.')))
        data = {'topic': 'Por que a moto engasga fria', 'title': 'Moto fria', 'scenes': [
            {'type': 'intro', 'label': 'Morreu', 'narration': 'A moto engasga e morre.'},
            {'type': 'final', 'label': 'Vela', 'narration': 'A vela solta a faísca.'}]}
        blank = {'objects': [{'kind': 'person', 'spot': 'centro', 'effect': 'nenhum', 'color': ''}], 'shot': 'medio', 'subtitle': '', 'keywords': []}
        plan = stage._apply_rules({'environment': 'sala', 'time': 'dia', 'scenes': [dict(blank), dict(blank)]}, data)
        self.assertEqual([s['objects'][0]['effect'] for s in plan['scenes']], ['engasgar', 'centelhar'])
        self.assertEqual(plan['scenes'][1]['focus'], 'spark_plug')
        self.assertEqual(plan['scenes'][0]['objects'][1]['kind'], 'mechanic')

    def test_other_topics_keep_the_original_character(self):
        data = {'topic': 'Por que o gelo derrete', 'title': 'Gelo', 'scenes': [
            {'type': 'intro', 'label': 'Gelo', 'narration': 'O gelo está frio.'}, {'type': 'final', 'label': 'Fim', 'narration': 'O gelo esquenta.'}]}
        blank = {'objects': [{'kind': 'ice', 'spot': 'centro', 'effect': 'nenhum', 'color': ''}], 'shot': 'medio', 'subtitle': '', 'keywords': []}
        plan = stage._apply_rules({'environment': 'sala', 'time': 'dia', 'scenes': [dict(blank), dict(blank)]}, data)
        self.assertEqual([o['kind'] for o in plan['scenes'][0]['objects']], ['ice', 'person'])


if __name__ == '__main__':
    unittest.main()
