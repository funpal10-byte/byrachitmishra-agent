"""Execute the workflow's real scheduling JavaScript with a fake GitHub API."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path
import yaml


@unittest.skipUnless(shutil.which('node'), 'Node is required to execute workflow JavaScript')
class GenerationWorkflowTests(unittest.TestCase):
    def evaluate(self, **scenario):
        workflow = yaml.safe_load((Path(__file__).parents[1]/'.github/workflows/generate.yml').read_text(encoding='utf-8'))
        script = workflow['jobs']['prepare']['steps'][0]['with']['script']
        harness = r'''
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const RealDate = Date;
global.Date = class extends RealDate { static now() { return RealDate.parse('2026-12-14T00:30:00Z'); } };
const s = input.scenario, output = {};
const github = {rest:{
  repos:{getContent:async()=> {if(!s.active) throw {status:404}; return {data:{content:Buffer.from(JSON.stringify(s.active)).toString('base64')}};}},
  git:{getTree:async()=>({data:{truncated:false,tree:Array.from({length:s.approvedCount||0},(_,i)=>({path:`content/approved/${s.approvedWeek}/${i}/post.json`}))}})},
  pulls:{list:async args=>({data:args.head.endsWith(s.openWeek||'absent')?[{state:'open'}]:[]})}
}};
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor;
new AsyncFunction('github','context','core','process',input.script)(github,
 {repo:{owner:'owner',repo:'repo'}}, {setOutput:(k,v)=>output[k]=v,notice:()=>{}},
 {env:{REQUESTED_WEEK:s.requested||''}}).then(()=>console.log(JSON.stringify(output)))
 .catch(error=>{console.error(error);process.exitCode=1;});
'''
        result = subprocess.run(['node','-e',harness], input=json.dumps({'script':script,'scenario':scenario}),
                                text=True, capture_output=True, check=True)
        return json.loads(result.stdout)

    def test_monday_rollover_resumes_unfinished_week(self):
        result = self.evaluate(active={'week':'2026-12-14','run_id':123})
        self.assertEqual(result['week'], '2026-12-14')
        self.assertEqual(result['recovery_run'], '123')
        self.assertEqual(result['needed'], 'true')

    def test_approved_or_reviewable_week_does_not_block_next_week(self):
        for scenario in ({'approvedWeek':'2026-12-14','approvedCount':10}, {'openWeek':'2026-12-14'}):
            result = self.evaluate(active={'week':'2026-12-14','run_id':123}, **scenario)
            self.assertEqual(result['week'], '2026-12-21')
            self.assertEqual(result['recovery_run'], '')

    def test_explicit_recovery_and_fifteen_post_skip(self):
        result = self.evaluate(requested='2026-12-28', active={'week':'2026-12-14','run_id':123})
        self.assertEqual(result['week'], '2026-12-28')
        result = self.evaluate(approvedWeek='2026-12-21', approvedCount=15)
        self.assertEqual(result['needed'], 'false')
