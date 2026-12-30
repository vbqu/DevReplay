"""DevReplay browser smoke tests by vbqu. Run with python test.py."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright


def run(folder):
    def git(*args):
        return subprocess.check_output(['git', '-C', folder, *args])
    git('init', '-q')
    git('config', 'user.name', 'Test Author')
    git('config', 'user.email', 'test@example.invalid')
    for subject in ['A new start', 'Žluťoučký 🦊', 'Finish the reel']:
        git('commit', '-q', '--allow-empty', '-m', subject)
    log = folder / 'example.tsv'
    log.write_bytes(git('log', '--no-show-signature', '--encoding=UTF-8',
                        '--format=%ct%x09%h%x09%an%x09%s', 'HEAD'))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
        page = browser.new_page(viewport={'width': 1360, 'height': 940})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.set_default_timeout(60000)
        page.goto(Path(__file__).with_name('DevReplay.html').resolve().as_uri())
        page.click('#play')
        page.screenshot(path='preview.png')
        assert page.evaluate('historyRows.length') == 864
        page.set_viewport_size({'width': 375, 'height': 812})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('#open')
        assert '\n' not in page.inner_text('#command')
        page.set_input_files('#file', {'name': 'bad.tsv', 'mimeType': 'text/plain', 'buffer': b'bad'})
        page.wait_for_selector('#error:not(:empty)')
        page.set_input_files('#file', log)
        page.wait_for_selector('#importer', state='hidden')
        assert page.is_checked('#privacy')
        assert page.evaluate('historyRows.length') == 3
        assert 'Žluťoučký' in page.evaluate('JSON.stringify(historyRows)')
        page.locator('#seek').press('End')
        assert page.evaluate('progress') == 1
        page.uncheck('#privacy')
        page.select_option('#palette', label='Sunset')
        with page.expect_download() as shot:
            page.click('#shot')
        assert shot.value.path().read_bytes().startswith(b'\x89PNG')
        page.select_option('#length', label='10 s')
        page.click('#export')
        page.click('#export')
        page.wait_for_function('recording === null')
        with page.expect_download() as video:
            page.click('#export')
        target = folder / 'clip.webm'
        video.value.save_as(target)
        assert target.stat().st_size > 10000
        if shutil.which('ffprobe'):
            metadata = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                '-show_entries','stream=width,height','-of','csv=p=0', target])
            assert metadata.strip() == b'1920,1080'
        assert not errors, errors
        browser.close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
    print('DevReplay smoke tests passed.')
