import os
import base64
import json
import re
from flask import Flask, render_template, request, jsonify
import anthropic
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/shindan", methods=["POST"])
def shindan():
    try:
        return _shindan_inner()
    except Exception as e:
        return jsonify({"error": f"サーバーエラー: {str(e)}"}), 500

def _shindan_inner():
    image_files = request.files.getlist("images")
    if not image_files or image_files[0].filename == "":
        return jsonify({"error": "画像がアップロードされていません"}), 400

    service_name = request.form.get("service_name", "").strip()
    target = request.form.get("target", "").strip()
    context = ""
    if service_name:
        context += f"・商品・サービス名：{service_name}\n"
    if target:
        context += f"・ターゲット（このLPで集めたい客層）：{target}\n"

    image_content = []
    for f in image_files:
        image_content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": f.content_type,
                "data": base64.standard_b64encode(f.read()).decode("utf-8"),
            },
        })

    prompt = """あなたはLP（ランディングページ）の設計とマーケティングに精通したデザイナーです。
添付のスクリーンショットはLPのファーストビュー（最初に見える部分）です。
見込み客が最初に目にするこの画面だけを見て、以下の3項目を評価してください。

スクロール先にある実績・お客様の声・詳細説明などは画像に含まれていないため、評価対象外です。あくまでファーストビューに映っている情報だけで判断してください。
"""
    if context:
        prompt += f"""
以下の情報をもとに評価してください：
{context}
"""

    prompt += """
【評価項目】
1. 3秒で伝わるか - 何のサービスか・誰向けかが一瞬で伝わるか
2. キャッチコピーの刺さり - ターゲットが「自分のことだ」と感じる言葉になっているか
3. 次の行動への導線 - 続きを読みたい・申し込みたいと思える流れになっているか

コメントは以下のルールで書いてください：
- 非エンジニア・非マーケターの一般女性が読んでも一度で理解できる言葉を使う
- 専門用語（ファーストビュー・CTA・ヒーローコピーなど）は使わない。使う場合はカッコ内に簡単な説明を入れる
- 構成は必ず「一言で何が問題か（1文）」＋改行＋「→ 具体的にどう直すか（1文）」の2行のみ
- 「→」で始まる改善案は必ず1文で収める
- 「良い」評価の場合は「何が良いか（1文）」のみでOK
- 「〜と良いでしょう」ではなく「〜に変えてみてください」など行動が明確な言葉にする

最後のカテゴリの後に、以下のキーで総評を1つ追加してください：
{"name": "まとめ", "rating": "総評", "comment": "3項目を踏まえて『一番先に直すべきことは○○です』と一言で伝え、『LPは見た目だけでなく、読んだ人が自然に次の行動に進む設計が大切です。気になる方はLINEでご相談ください。』で締めくくる。"}

以下のJSON形式のみで回答してください（他のテキストは不要）：
{"categories": [{"name": "3秒で伝わるか", "rating": "良い", "comment": "コメント"}, ...]}

ratingは「良い」「要改善」「弱い」の3段階で評価してください。まとめのratingは必ず「総評」にしてください。"""

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": [
                    *image_content,
                    {
                        "type": "text",
                        "text": prompt
                    }
                ],
            }
        ],
    )

    result_text = message.content[0].text.strip()
    if result_text.startswith("```"):
        result_text = result_text.split("\n", 1)[1]
        result_text = result_text.rsplit("```", 1)[0].strip()
    try:
        result_data = json.loads(result_text)
        return jsonify(result_data)
    except json.JSONDecodeError:
        pass
    return jsonify({"result": result_text})

if __name__ == "__main__":
    app.run(debug=True)
