import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from agent import config, blog_pool, content_strategy as strategy, editorial, media_review, metrics, experiments, publish, generate


def decision(i):
    return dict(cluster=strategy.CLUSTERS[i % len(strategy.CLUSTERS)], key=f'decision for reader {i}',
                question=f'Which specific decision {i}?', tool=f'Apply this distinct method {i}',
                novelty=f'Differs from prior work by {i}')


def evidence_post():
    source={'link':'https://example.com/blog','body':'Name the decision owner before starting the work.'}
    hook='Who owns the decision?'
    post={'content_version':4,'format':'carousel','hook':hook,'caption':hook,
          'slides':[{'headline':hook},{'body':source['body']}],
          'hook_candidates':[hook,'A brief needs an owner','Before work begins'],
          'hook_reason':'Names the decision that the example will help the reader make.',
          'claim_support':[dict(claim=source['body'],source_excerpt=source['body'],
            source_url=source['link'],scope='Proposed method, not a measured universal outcome.',basis='proposed_advice')]}
    return post,source


class StrategyTests(unittest.TestCase):
    def test_evidence_repair_selects_existing_strings_after_copy_edit(self):
        p,s=evidence_post()
        p['claim_support'][0]['claim']='Outdated copy before the visual rewrite'
        entry=dict(claim_index=1,source_index=0,basis='proposed_advice',scope='Proposed method, not a measured outcome.')
        with patch.object(generate.llm,'generate',return_value=json.dumps({'entries':[entry]})):
            generate._repair_evidence_quotes(p,s)
        self.assertEqual(strategy.evidence_problems(p,s),[])
        self.assertEqual(p['claim_support'][0]['source_excerpt'],s['body'])

    def test_evidence_repair_rejects_invalid_indices_and_unsupported_mapping(self):
        for entries in ([], [dict(claim_index=-1,source_index=0)], [dict(claim_index=0,source_index=100)]):
            p,s=evidence_post();p['claim_support'][0]['claim']='Outdated text'
            old=copy.deepcopy(p['claim_support'])
            with patch.object(generate.llm,'generate',return_value=json.dumps({'entries':entries})):
                generate._repair_evidence_quotes(p,s)
            self.assertEqual(p['claim_support'],old)
            self.assertTrue(strategy.evidence_problems(p,s))

    def test_short_reel_budget_remains_readable_with_two_diagrams(self):
        from agent.video import beat_durations
        beats=[{'onscreen':'one two three four five six seven eight'} for _ in range(6)]
        for b in beats[1:3]:
            b['onscreen']='Check the owner'
            b['visual']={'kind':'checklist','items':[{'label':'Owner','detail':'Name one person'},
                {'label':'Decision','detail':'Name the next step'}], 'note':'Suggested check'}
        self.assertLessEqual(sum(beat_durations(beats,readable=True)),35)
        beats[0]['onscreen']='word '*80
        self.assertGreater(sum(beat_durations(beats,readable=True)),35)

    def test_reworded_legacy_arguments_are_blocked(self):
        for a,b in [
            ('Adjectives cannot define your brand voice','Your prompt needs more than adjectives'),
            ('AI drafts fast. Approval backlog grows','Production speed leaves a review queue'),
            ('AI search ignores your marketing blog','AI search does not read your website')]:
            self.assertTrue(editorial.duplicate_problems({'hook':a},[{'hook':b}]))
        self.assertEqual(editorial.duplicate_problems({'hook':'Choose a customer handover owner'},[{'hook':'Price the cost of delivery delays'}]),[])

    def test_exact_decision_is_blocked_even_when_words_change(self):
        self.assertTrue(editorial.duplicate_problems({'reader_decision':decision(0)},[{'reader_decision':decision(0)}]))

    def test_whole_week_diversity_and_exact_slots(self):
        plan={str(i):decision(i) for i in range(10)}
        self.assertEqual(strategy.plan_problems(plan,plan),[])
        plan['2']['cluster']=plan['0']['cluster'];plan['3']['cluster']=plan['0']['cluster']
        self.assertTrue(strategy.plan_problems(plan,plan))
        self.assertTrue(strategy.plan_problems(plan,['wrong']))

    def test_source_selection_cannot_fill_week_with_one_topic(self):
        articles=[dict(title=f'AI approval copy {i}',link=f'https://example.com/{i}') for i in range(15)]
        brand=config.load_brand()
        with self.assertRaisesRegex(ValueError,'distinct reader topics'):
            blog_pool.plan_articles(articles,brand.slots,brand.pillars,[])

    def test_plan_retry_reuses_decisions_without_calling_provider(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); plan={'slot':decision(0)}
            sources={'slot':dict(title='Article',link='https://example.com',body='Source text')}
            with patch.object(strategy.llm,'generate',return_value=json.dumps(plan)) as call:
                self.assertEqual(strategy.decision_plan(root,sources,[]),plan)
                self.assertEqual(strategy.decision_plan(root,sources,[]),plan)
                self.assertEqual(call.call_count,1)

    def test_source_quote_hook_and_unsupported_numbers(self):
        p,s=evidence_post();self.assertEqual(strategy.evidence_problems(p,s),[])
        p['caption']+=' Saves 90% of time.'
        self.assertTrue(any('Quantitative' in x for x in strategy.evidence_problems(p,s)))
        p,s=evidence_post();p['claim_support'][0]['source_excerpt']='Invented source quote that is not in the article.'
        self.assertTrue(any('verbatim' in x for x in strategy.evidence_problems(p,s)))
        p,s=evidence_post();p['hook_candidates']=['same']*3
        self.assertTrue(any('hook_candidates' in x for x in strategy.evidence_problems(p,s)))

    def test_pixels_and_caption_are_bound_to_approval(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);Image.new('RGB',(1080,1350),'white').save(root/'slide.jpg')
            p,s=evidence_post();p['images']=['old/queue/slide.jpg']
            with patch.object(media_review.llm,'generate',return_value='{"approved":true,"issues":[]}') as call:
                p['media_review']=media_review.review_media(p,root)
                self.assertTrue(media_review.approval_valid(p,root))
                blocks=call.call_args.kwargs['messages'][0]['content']
                self.assertEqual(sum(b['type']=='image' for b in blocks),2)
            changed=copy.deepcopy(p);changed['caption']+=' Changed promise.'
            self.assertFalse(media_review.approval_valid(changed,root))
            Image.new('RGB',(1080,1350),'black').save(root/'slide.jpg')
            self.assertFalse(media_review.approval_valid(p,root))

    def test_visual_critic_rejection_blocks_approval(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);Image.new('RGB',(1080,1350)).save(root/'slide.jpg')
            p,s=evidence_post();p['images']=['slide.jpg']
            with patch.object(media_review.llm,'generate',return_value='{"approved":false,"issues":["Tiny text"]}'):
                with self.assertRaisesRegex(ValueError,'Tiny text'):media_review.review_media(p,root)

    def test_metrics_pagination_and_missing_are_not_zero(self):
        with patch.object(metrics,'_get',side_effect=[{'data':[{'id':'1'}],'paging':{'next':'opaque','cursors':{'after':'cursor'}}},{'data':[{'id':'2'}]}]) as call:
            self.assertEqual([r['id'] for r in metrics.recent_media(100)],['1','2'])
            self.assertEqual(call.call_args.args[1]['after'],'cursor')
        with patch.object(metrics,'recent_media',return_value=[{'id':'1','caption':'hook'}]),patch.object(metrics,'insights',return_value={'reach':0}):
            row=metrics.collect()['posts'][0]
            self.assertEqual(row['reach'],0);self.assertIsNone(row['saved'])

    def test_same_age_observations_do_not_overwrite_or_backfill(self):
        with tempfile.TemporaryDirectory() as d:
            data={'fetched_at':'2026-11-30T12:00:00+00:00','posts':[{'id':'1','posted':'2026-11-29T11:00:00Z','reach':10}]}
            rows=metrics.save_observations(data,Path(d));self.assertEqual(rows[0]['measurement_window'],'24h')
            data['posts'][0]['reach']=99
            self.assertEqual(metrics.save_observations(data,Path(d))[0]['reach'],10)
            data['posts'][0]['id']='2';data['posts'][0]['posted']='2026-10-01T11:00:00Z'
            self.assertEqual(len(metrics.save_observations(data,Path(d))),1)

    def test_duplicate_lookup_preserves_identity_and_fails_closed(self):
        item={'id':'123','caption':'Same hook\nBody','timestamp':'2026-11-01T00:00:00Z'}
        with patch.object(publish,'_get',return_value={'data':[item]}):
            self.assertEqual(publish.recent_captions()['same hook'],[item])
        with patch.object(publish,'_get',side_effect=RuntimeError('unavailable')):
            with self.assertRaises(RuntimeError):publish.recent_captions()
