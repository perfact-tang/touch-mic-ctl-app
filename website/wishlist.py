from art import LOGO, icon
from content import LANGUAGES

COPY = {
    'zh': dict(
        cta='报名封闭测试', hint='招募 Android 测试者 · 请连续参与至少 14 天',
        title='加入 TouchMic 封闭测试', back='返回首页',
        intro='留下你在 Android 手机上登录 Google Play 的邮箱。我们会手动把你加入测试名单，再通过邮件发送测试链接。',
        note='请用同一个账号打开邮件里的链接，选择加入测试，并连续参与至少 14 天。填写此表不会自动加入测试。',
        label='Google Play 账号邮箱', consent='我同意为本次测试保存邮箱并接收邀请邮件。',
        submit='提交报名', busy='正在提交…', success='报名已收到', after='请留意邮箱和垃圾邮件文件夹。邀请由我们手动发送，收到链接后还需在 Google Play 确认加入。',
        error='暂时无法确认提交结果，请检查网络后重试。', invalid='请输入有效的邮箱，并勾选同意接收测试邀请。',
        privacy='官网测试报名', disclosure='报名后，你的邮箱、页面语言、报名时间和邀请状态会保存在东京的 Google Cloud Firestore 中，仅用于管理 TouchMic 封闭测试和发送邀请。网页不会公开名单。需要退出名单或删除记录，请联系下方邮箱。'),
    'ja': dict(
        cta='テストに申し込む', hint='Android 版テスター募集中 · 14 日間以上の継続参加',
        title='クローズドテストに申し込む', back='ホームに戻る',
        intro='Android スマホで Google Play にログインしているアカウントのメールアドレスを入力してください。手動でリストに登録し、参加リンクをメールでお送りします。',
        note='メールのリンクを同じアカウントで開き、参加を確定してから 14 日間以上続けてご参加ください。このフォームの送信だけでは参加は確定しません。',
        label='Google Play のメールアドレス', consent='テスト用にメールアドレスを保存し、招待メールを受け取ることに同意します。',
        submit='申し込む', busy='送信中…', success='お申し込みを受け付けました', after='招待メールは手動でお送りします。迷惑メールフォルダもご確認ください。リンクが届いたら Google Play で参加を確定してください。',
        error='送信を確認できませんでした。接続を確認して再度お試しください。', invalid='有効なメールアドレスを入力し、招待メールの受信に同意してください。',
        privacy='ウェブサイトでのテスト申し込み', disclosure='メールアドレス、ページの言語、申込日時、招待状況を東京の Google Cloud Firestore に保存し、TouchMic のクローズドテストの管理と招待にのみ使用します。リストは公開しません。登録の解除やデータの削除は下記までご連絡ください。'),
    'en': dict(
        cta='Join the closed test', hint='Android closed test · At least 14 days',
        title='Join the TouchMic closed test', back='Back to home',
        intro='Enter the email you use for Google Play on your Android phone. We’ll add you to the tester list manually and email you a link.',
        note='Open the link with that same account, opt in on Google Play and stay enrolled for at least 14 consecutive days. Signing up here alone does not enroll you.',
        label='Google Play email address', consent='I agree to have my email saved for this test and to receive an invitation.',
        submit='Request an invitation', busy='Submitting…', success='You’re on the list', after='We send invitations manually. Check your inbox and spam folder for the link, then confirm your participation on Google Play.',
        error='We couldn’t confirm your submission. Check your connection and try again.', invalid='Enter a valid email address and agree to receive the invitation.',
        privacy='Website test signup', disclosure='We store your email, page language, signup time and invitation status in Google Cloud Firestore in Tokyo solely to manage the TouchMic closed test and send invitations. The list is not public. To leave the list or request deletion, contact us below.')
}

def signup(code, root=False):
    from privacy import policies
    tag, label, t = LANGUAGES[code]
    c = COPY[code]
    options = ''.join(f'<a href="/{k}/wishlist/" lang="{lang}" data-lang="{k}" aria-current="{str(k==code).lower()}">{name}</a>' for k,(lang,name,_) in LANGUAGES.items())
    choose = '<script src="/choose.js"></script>' if root else ''
    return f"""<!doctype html>
<html lang="{tag}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">{choose}
<title>TouchMic · {c['cta']}</title>
<link rel="icon" href="/logo.svg"><link rel="stylesheet" href="/site.css">
<script src="/site.js" defer></script><script src="/wishlist.js" defer></script></head>
<body><header><div class="wrap">
<a class="brand" href="/{code}/">{LOGO}TouchMic</a>
<details class="language"><summary aria-label="{t['language']}">{icon('globe')}{label}{icon('down')}</summary><div>{options}</div></details>
</div></header>
<main class="signup wrap">
<a href="/{code}/">← {c['back']}</a>
<div class="platform">{icon('android')} Android · Google Play</div>
<form data-lang="{code}" data-error="{c['error']}" data-invalid="{c['invalid']}" data-busy="{c['busy']}" novalidate>
<h1>{c['title']}</h1><p>{c['intro']}</p>
<label for="email">{c['label']}</label>
<input id="email" type="email" autocomplete="email" required maxlength="254" placeholder="you@example.com" autocapitalize="none" spellcheck="false">
<label class="consent"><input id="agree" type="checkbox" required>{c['consent']}</label>
<a href="/{code}/privacy/#wishlist" target="_blank" rel="noopener">{policies[code][0]} ↗</a>
<button class="primary" disabled>{c['submit']}</button>
<div role="alert"></div><p class="note">{c['note']}</p>
</form>
<section hidden tabindex="-1"><h1>{c['success']}</h1><p>{c['after']}</p></section>
</main></body></html>"""
