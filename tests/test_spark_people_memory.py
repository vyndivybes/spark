"""People profiles stay local, project-scoped, and separate from authorization."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from spark_workbench import Workbench, WorkbenchError
from spark_workspace import SparkWorkspace


class PeopleMemoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_enrollment_match_conflict_pause_and_removal(self):
        def synthetic_embedding(modality, sample):
            if sample == b'noise-or-low-light':
                raise ValueError('Insufficient quality')
            return 'fixture-model', {'A': [1, 0, 0], 'B': [0, 1, 0], 'U': [0, 0, 1]}[chr(sample[0])]

        with tempfile.TemporaryDirectory() as folder, patch(
            'spark_people_memory.embedding', side_effect=synthetic_embedding,
        ):
            wb = Workbench(SparkWorkspace(folder))
            for profile_id, name in (('owner', 'Asha'), ('', 'Taylor')):
                profile = await wb.execute('people_save', 'alpha', {
                    'profile_id': profile_id, 'name': name, 'pronunciation': name,
                    'relationship': 'Colleague', 'notes': f'{name} context',
                })
                prefix = b'A' if profile_id else b'B'
                for modality in ('face', 'voice'):
                    payload = {'profile_id': profile['id'], 'modality': modality,
                               'samples': [prefix+b'1', prefix+b'2', prefix+b'3']}
                    with self.assertRaises(WorkbenchError):
                        await wb.execute('people_enroll', 'alpha', {**payload, 'consent': False})
                    await wb.execute('people_enroll', 'alpha', {**payload, 'consent': True})
            wb = Workbench(SparkWorkspace(folder))

            async def recognize(**samples):
                return (await wb.execute('people_recognize', 'alpha', {'samples': samples}))['people_recognition']

            self.assertEqual((await recognize(face=b'A4', voice=b'A5'))['notes'], 'Asha context')
            self.assertEqual((await recognize(voice=b'B4'))['name'], 'Taylor')
            self.assertEqual((await recognize(face=b'A4', voice=b'B4'))['name'], 'Unknown person')
            self.assertTrue((await recognize(voice=b'U4'))['needs_confirmation'])
            self.assertTrue((await recognize(face=b'noise-or-low-light'))['needs_confirmation'])
            await wb.execute('people_recognition_pause', 'alpha', {'paused': True})
            self.assertEqual((await recognize(face=b'A4'))['reason'], 'Recognition paused')
            await wb.execute('people_recognition_pause', 'alpha', {'paused': False})
            await wb.execute('people_remove_enrollment', 'alpha', {
                'profile_id': 'owner', 'modality': 'voice', 'approved': True,
            })
            self.assertEqual((await recognize(voice=b'A4'))['name'], 'Unknown person')
            await wb.execute('people_delete', 'alpha', {'profile_id': 'owner', 'approved': True})
            self.assertEqual((await recognize(face=b'A4'))['name'], 'Unknown person')

    async def test_owner_and_notes_only_profile_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            first = Workbench(SparkWorkspace(folder))
            owner = {
                "profile_id": "owner", "name": "Asha", "pronunciation": "AH-sha",
                "relationship": "", "notes": "",
            }
            await first.execute("people_save", "alpha", owner)
            await first.execute("people_save", "alpha", {**owner, "pronunciation": "AA-sha"})
            person = await first.execute("people_save", "alpha", {
                "profile_id": "", "name": "Taylor", "pronunciation": "",
                "relationship": "Colleague", "notes": "Works on fixtures",
            })

            restarted = Workbench(SparkWorkspace(folder))
            stored = (await restarted.execute("people_list", "alpha", {}))["people_profiles"]
            self.assertEqual([row["id"] for row in stored], ["owner", person["id"]])
            self.assertEqual(stored[0]["pronunciation"], "AA-sha")
            self.assertEqual(stored[1]["notes"], "Works on fixtures")
            self.assertEqual(await restarted.execute("people_list", "beta", {}), {"people_profiles": []})
            with self.assertRaises(WorkbenchError):
                await restarted.execute("people_delete", "alpha", {"profile_id": person["id"], "approved": "false"})
            result = await restarted.execute("people_delete", "alpha", {"profile_id": person["id"], "approved": True})
            self.assertTrue(result["deleted"])
            self.assertEqual(len((await restarted.execute("people_list", "alpha", {}))["people_profiles"]), 1)
