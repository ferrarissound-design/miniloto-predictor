"""Run with python tests/browser_regression.py (Playwright and Chromium)."""
import json
import shutil
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ROUND = json.loads((ROOT / 'data/draws.json').read_text())[-1]['r'] + 1


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        if self.server.unavailable and self.path == '/data/draws.json':
            return self.send_error(503)
        super().do_GET()

    def log_message(self, *args):
        pass


class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.server = server
        server.unavailable = False
        cls.addClassCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.shutdown)
        cls.url = f'http://127.0.0.1:{server.server_port}/'
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(viewport={'width': 390, 'height': 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.page.route('https://**/*', lambda r: r.abort())
        self.errors = []
        self.page.on('pageerror', lambda e: self.errors.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def start(self):
        self.page.goto(self.url)
        self.page.wait_for_selector('#lines .line')

    def paste(self, date):
        self.page.click('[data-tab=data]')
        self.page.fill('#paste', f'第{ROUND}回 {date} 01 02 03 04 05 06')
        self.page.click('#parse')

    def test_rankings_on_small_screen(self):
        p = self.page
        p.set_viewport_size({'width': 320, 'height': 800})
        self.start()
        p.click('[data-tab=stats]')
        expect(p.locator('#ranking tbody tr')).to_have_count(6, timeout=15000)
        expect(p.locator('#triples li')).to_have_count(10)
        for column, depth in enumerate([100, 500, 1000]):
            p.click(f'[data-period="{depth}"]')
            expect(p.locator('#verdict')).to_contain_text(f'過去{depth}回')
            rates = p.locator('#ranking tbody tr').evaluate_all(
                '(rows, i) => rows.map(row => parseFloat(row.cells[i+1].textContent))',
                column)
            self.assertEqual(rates, sorted(rates, reverse=True))
        self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= innerWidth'))

    def test_backup_round_trip(self):
        self.start()
        p = self.page
        p.click('#go')
        p.click('[data-v="5"]')
        p.click('#saveFav')
        p.click('[data-tab=history]')
        p.locator('.ticket input').first.check()
        p.click('[data-tab=money]')
        p.fill('#spent', '600')
        p.fill('#paid', '900')
        p.click('#purchase button')
        expect(p.locator('#totals')).to_contain_text('150.0%')
        p.click('[data-tab=data]')
        keys = ['ml-predictions-v1', 'ml-ledger-v1', 'ml-favorites-v1']

        def stored():
            return p.evaluate('keys => keys.map(k => JSON.parse(localStorage.getItem(k)))', keys)

        original = stored()
        self.assertEqual([len(rows) for rows in original], [1, 1, 1])
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / 'backup.json'
            with p.expect_download() as download:
                p.click('#download')
            download.value.save_as(backup)
            p.evaluate('keys => keys.forEach(k => localStorage.removeItem(k))', keys)
            p.reload()
            p.click('[data-tab=data]')
            p.set_input_files('#upload', backup)
            p.click('#cancelRestore')
            self.assertEqual(stored(), [None, None, None])
            p.set_input_files('#upload', backup)
            p.once('dialog', lambda dialog: dialog.accept())
            p.click('#restore')
            expect(p.locator('#backupStatus')).to_contain_text('復元しました')
        p.reload()
        expect(p.locator('#favorites .tools')).to_have_count(1)
        self.assertEqual(stored(), original)

    def test_purchased_lines(self):
        self.start()
        p = self.page
        p.set_viewport_size({'width': 320, 'height': 840})
        draw = json.loads((ROOT / 'data/draws.json').read_text())[-1]
        loss = [v for v in range(1, 32) if v not in draw['n']][:5]
        entry = dict(r=draw['r'], id='mix', time=100, lines=[draw['n'], loss])
        p.evaluate("x => localStorage.setItem('ml-predictions-v1',JSON.stringify([x]))", entry)
        p.reload()
        p.click('[data-tab=history]')
        marks = p.locator('.ticket input')
        expect(marks).to_have_count(2)
        expect(marks.first).not_to_be_checked()
        marks.last.check()
        p.reload()
        p.click('[data-tab=history]')
        expect(marks.last).to_be_checked()
        p.check('#boughtOnly')
        expect(marks).to_have_count(1)
        expect(p.locator('#scoreHeadline')).to_contain_text('0 / 1回')
        expect(p.locator('#journal button')).to_have_count(0)
        p.uncheck('#boughtOnly')
        marks.first.check()
        p.check('#boughtOnly')
        expect(p.locator('#scoreHeadline')).to_contain_text('1 / 1回')
        expect(p.locator('#scoreDetail')).to_contain_text('判定済み 2口')
        marks.last.click()
        expect(marks).to_have_count(1)
        marks.first.click()
        expect(marks).to_have_count(0)
        self.assertIsNone(p.evaluate("localStorage.getItem('ml-ledger-v1')"))
        p.uncheck('#boughtOnly')
        expect(marks).to_have_count(2)

    def test_personal_history(self):
        p = self.page
        p.set_viewport_size({'width': 320, 'height': 800})
        self.start()
        draw = json.loads((ROOT / 'data/draws.json').read_text())[-1]
        entries = [
            dict(r=draw['r'], id='hot', time=10, lines=[draw['n']]),
            dict(r=draw['r'], id='mix', time=20, lines=[draw['n']]),
            dict(r=ROUND, id='mix', time=30, lines=[[1, 2, 3, 4, 5]]),
        ]
        p.evaluate("x => localStorage.setItem('ml-predictions-v1',JSON.stringify(x))", entries)
        p.reload()
        p.click('[data-tab=history]')
        expect(p.locator('#scoreHeadline')).to_contain_text('100.0%')
        expect(p.locator('#prizes b').first).to_have_text('1口')
        expect(p.locator('#scoreDetail')).to_contain_text('結果待ちは1回分')
        p.select_option('#historyMethod', 'mix')
        expect(p.locator('#journal article')).to_have_count(2)
        p.once('dialog', lambda d: d.accept())
        p.locator('#journal button').first.click()
        expect(p.locator('#prizes')).to_be_hidden()
        expect(p.locator('#journal article')).to_have_count(1)
        p.select_option('#historyMethod', 'hot')
        expect(p.locator('#prizes b').first).to_have_text('1口')
        self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= innerWidth'))

    def test_first_offline_start(self):
        self.start()
        p = self.page
        p.wait_for_function("navigator.serviceWorker.ready.then(() => true)")
        p.context.set_offline(True)
        p.reload()
        expect(p.locator('#lines .line')).to_have_count(3)
        expect(p.locator('#sync2')).to_contain_text('保存したデータ')

    def test_network_failure_and_retry(self):
        p = self.page
        p.add_init_script("""localStorage.setItem('ml-ledger-v1',
          JSON.stringify([{r:1,cost:200,paid:0}]))""")
        self.server.unavailable = True
        self.addCleanup(setattr, self.server, 'unavailable', False)
        p.goto(self.url)
        expect(p.locator('#reload')).to_be_visible()
        for selector in ['#cnt', '#win', '#go', '#record', '#clr', '#impBtn']:
            expect(p.locator(selector)).to_be_disabled()
        p.dispatch_event('#cnt', 'change')
        expect(p.locator('#lines .line')).to_have_count(0)
        expect(p.locator('#reload')).to_be_visible()
        p.click('[data-tab=money]')
        expect(p.locator('#ledger')).to_contain_text('200円')
        p.click('[data-tab=predict]')
        self.server.unavailable = False
        p.click('#reload')
        expect(p.locator('#go')).to_be_enabled()
        expect(p.locator('#lines .line')).to_have_count(3)

    def test_manual_date_and_correction(self):
        self.start()
        p = self.page
        for date in ['2026年2月31日', '2025年2月29日', '2026年13月1日']:
            self.paste(date)
            expect(p.locator('#pvAdd')).to_have_count(0)
        self.paste('2026年12月8日')
        p.click('#pvAdd')
        self.paste('2026年12月15日')
        expect(p.locator('#pv')).to_contain_text('上書き')
        p.click('#pvAdd')
        p.reload()
        p.click('[data-tab=data]')
        expect(p.locator('#hist tr').first).to_contain_text('2026/12/15')
        self.paste('2026年12月15日')
        expect(p.locator('#pv')).to_contain_text('登録済み・同じ')

    def test_storage_failure_does_not_change_results(self):
        self.start()
        p = self.page
        p.evaluate("""() => {
          const write = Storage.prototype.setItem;
          Storage.prototype.setItem = function(k,v) {
            if (k === 'ml-extra' && window.full) throw new DOMException('full','QuotaExceededError');
            return write.call(this,k,v);
          };
          window.full = true;
        }""")
        self.paste('2026年12月15日')
        p.click('#pvAdd')
        expect(p.locator('#pmsg')).to_contain_text('保存できません')
        expect(p.locator('#pvAdd')).to_be_visible()
        expect(p.locator('#nextLbl')).to_contain_text(f'第{ROUND}回')
        self.assertIsNone(p.evaluate("localStorage.getItem('ml-extra')"))
        p.evaluate('window.full=false')
        p.click('#pvAdd')
        expect(p.locator('#nextLbl')).to_contain_text(f'第{ROUND+1}回')
        p.evaluate('window.full=true')
        p.click('.del')
        expect(p.locator('#historyMsg')).to_contain_text('保存できません')
        expect(p.locator('.del')).to_be_visible()
        p.reload()
        expect(p.locator('#nextLbl')).to_contain_text(f'第{ROUND+1}回')


if __name__ == '__main__':
    unittest.main()
