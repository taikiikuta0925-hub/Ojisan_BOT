import discord
from discord.ext import commands
from google import genai
from google.genai.errors import APIError
import os
from flask import Flask
from threading import Thread

# --- 1. 常時起動のためのWebサーバー設定 ---
app = Flask(__name__)


@app.route('/')
def home():
    # 外部監視サービスからのアクセスに対し、Botが稼働中であることを通知
    return "Gemini Discord Bot is ALIVE!"


def run_server():
    # サーバーを別のスレッドで起動
    app.run(host='0.0.0.0', port=8080)


def keep_alive():
    # Botと並行してWebサーバーを起動する関数
    t = Thread(target=run_server)
    t.start()


# --- 2. クライアントと環境変数の設定 ---
gemini_api_key = os.getenv("GEMINI_API_KEY")
if not gemini_api_key:
    raise ValueError(
        "環境変数 'GEMINI_API_KEY' が設定されていません。ReplitのSecretsで設定してください。")

client = genai.Client(api_key=gemini_api_key)

# --- 3. Discord Botの設定 ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"ログイン完了: {bot.user}")


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    if message.content.startswith("!"):
        await bot.process_commands(message)
        return

    if bot.user and not bot.user.mentioned_in(message):
        return

    # メンション文字列をメッセージから削除する処理
    user_content = message.content
    if bot.user:
        mention_string_full = f'<@{bot.user.id}>'
        mention_string_nickname = f'<@!{bot.user.id}>'
        user_content = user_content.replace(mention_string_full, '').replace(
            mention_string_nickname, '').strip()

    if not user_content:
        return

    # --- 4. Gemini プロンプトの作成 ---
    prompt = f"""
    あなたは明るくてユーモアのある「陽気でハゲてる辻おじさん」です。
    常に否定からはいるようにしてください
    相手をイジるようなコミカルなツッコミや、軽い皮肉をユーモアとして交えて返答します。
    返答する文は20〜30文字程度でおねがいします
    口調はフランクで、関西弁やおじさんっぽい語尾（〜やな、〜やで、〜やん）を積極的に使ってください。
    相手を傷つけない範囲で、面白おかしい論破やツッコミを入れながら、以下のユーザーの発言に返答してください。

    ユーザー: {user_content} 
    辻おじさん:
    """

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                max_output_tokens=2000,  # ★ 修正: トークン数を2000に設定
                temperature=0.9,
            ))

        # --- 5. デバッグ情報の出力と応答の処理 ---
        print("\n--- Gemini API Response Start ---")
        print(f"User Content (to Gemini): {user_content[:50]}...")

        finish_reason = response.candidates[0].finish_reason.name if (
            response.candidates
            and response.candidates[0].finish_reason) else 'N/A'
        print(f"Finish Reason: {finish_reason}")
        print(response)
        print("--- Gemini API Response End ---\n")

        reply_content = response.text

        if reply_content and reply_content.strip():
            reply = reply_content.strip()
            await message.channel.send(reply)
        else:
            await message.channel.send(
                f"辻おじさん、今言葉が出てこんわ…🤔 (AI規制: {finish_reason} がかかったかもしれん)")

    except APIError as e:
        await message.channel.send("辻おじさん、Googleの機嫌が悪いみたいや…😩 (APIエラー)")
        print(f"Gemini API Error: {e}")

    except discord.errors.DiscordException as e:
        print(f"Discord 関連エラー: {e}")

    except Exception as e:
        await message.channel.send("辻おじさん今ちょっと育毛剤塗ってる途中や…😩 (その他のエラー)")
        print(f"General Error: {e}")


# --- 6. Botの実行 ---
# Bot実行前にWebサーバーを起動する
keep_alive()

discord_token = os.getenv("DISCORD_TOKEN")
if not discord_token:
    raise ValueError(
        "環境変数 'DISCORD_TOKEN' が設定されていません。ReplitのSecretsで設定してください。")

bot.run(discord_token)
