"""English, Hindi and Japanese text for the PredictX shared interface.

Use translate("English source text", language). Untranslated text safely
falls back to English, allowing pages to be localized incrementally.
"""

LANGUAGES = {
    "en": "English",
    "hi": "हिन्दी",
    "ja": "日本語",
}

# English source text: (Hindi, Japanese)
_TRANSLATIONS = {
    "Dashboard": ("डैशबोर्ड", "ダッシュボード"),
    "Industrial Intelligence": ("औद्योगिक बुद्धिमत्ता", "産業インテリジェンス"),
    "Workspace": ("कार्यक्षेत्र", "ワークスペース"),
    "Overview": ("अवलोकन", "概要"),
    "Live Monitoring": ("लाइव निगरानी", "リアルタイム監視"),
    "Control Center": ("नियंत्रण केंद्र", "コントロールセンター"),
    "Alert Center": ("अलर्ट केंद्र", "アラートセンター"),
    "Historical Analytics": ("ऐतिहासिक विश्लेषण", "履歴分析"),
    "AI Explainability": ("AI व्याख्यात्मकता", "AIの説明可能性"),
    "Administration": ("प्रशासन", "管理"),
    "User Management": ("उपयोगकर्ता प्रबंधन", "ユーザー管理"),
    "Dataset Management": ("डेटासेट प्रबंधन", "データセット管理"),
    "Activity Logs": ("गतिविधि लॉग", "アクティビティログ"),
    "System Settings": ("सिस्टम सेटिंग्स", "システム設定"),
    "Account": ("खाता", "アカウント"),
    "Personal Settings": ("व्यक्तिगत सेटिंग्स", "個人設定"),
    "Logout": ("लॉग आउट", "ログアウト"),
    "Admin": ("प्रशासक", "管理者"),
    "Worker": ("कर्मचारी", "作業者"),
    "Collapse sidebar": ("साइडबार छोटा करें", "サイドバーを折りたたむ"),
    "Expand sidebar": ("साइडबार खोलें", "サイドバーを展開する"),
    "Dashboard navigation": ("डैशबोर्ड नेविगेशन", "ダッシュボードナビゲーション"),
    "Open navigation": ("नेविगेशन खोलें", "ナビゲーションを開く"),
    "Coming soon": ("जल्द उपलब्ध", "近日公開"),
    "Switch theme": ("थीम बदलें", "テーマを切り替える"),
    "Simulation Environment": ("सिमुलेशन परिवेश", "シミュレーション環境"),
    "Manage your account information and security.": (
        "अपने खाते की जानकारी और सुरक्षा प्रबंधित करें।",
        "アカウント情報とセキュリティを管理します。",
    ),
    "Account role": ("खाते की भूमिका", "アカウントの権限"),
    "Account status": ("खाते की स्थिति", "アカウントの状態"),
    "Active": ("सक्रिय", "有効"),
    "Member since": ("सदस्यता प्रारंभ", "登録日"),
    "Profile information": ("प्रोफ़ाइल जानकारी", "プロフィール情報"),
    "Full name": ("पूरा नाम", "氏名"),
    "Email address": ("ईमेल पता", "メールアドレス"),
    "Username": ("उपयोगकर्ता नाम", "ユーザー名"),
    "Save changes": ("बदलाव सहेजें", "変更を保存"),
    "Password security": ("पासवर्ड सुरक्षा", "パスワードのセキュリティ"),
    "Current password": ("वर्तमान पासवर्ड", "現在のパスワード"),
    "New password": ("नया पासवर्ड", "新しいパスワード"),
    "Confirm new password": ("नए पासवर्ड की पुष्टि करें", "新しいパスワードを確認"),
    "Use at least 12 characters. Changing your password signs you out of existing sessions.": (
        "कम से कम 12 अक्षरों का उपयोग करें। पासवर्ड बदलने पर मौजूदा सत्रों से लॉग आउट हो जाएगा।",
        "12文字以上を使用してください。パスワードを変更すると既存のセッションからログアウトします。",
    ),
    "Change password": ("पासवर्ड बदलें", "パスワードを変更"),
    "Language preference": ("भाषा प्राथमिकता", "言語設定"),
    "Display language": ("प्रदर्शन भाषा", "表示言語"),
    "Choose the language for your dashboard interface.": (
        "अपने डैशबोर्ड की भाषा चुनें।", "ダッシュボードの表示言語を選択してください。",
    ),
    "Save language": ("भाषा सहेजें", "言語を保存"),
    "Language updated successfully.": ("भाषा सफलतापूर्वक बदल गई।", "言語を変更しました。"),
    "Unsupported language.": ("यह भाषा समर्थित नहीं है।", "対応していない言語です。"),
    "Unable to save your language preference.": (
        "भाषा प्राथमिकता सहेजी नहीं जा सकी।", "言語設定を保存できませんでした。",
    ),
    "Profile updated successfully.": (
        "प्रोफ़ाइल सफलतापूर्वक अपडेट हो गई।", "プロフィールを更新しました。",
    ),
    "Current password is incorrect.": ("वर्तमान पासवर्ड गलत है।", "現在のパスワードが正しくありません。"),
    "New password must be different.": ("नया पासवर्ड अलग होना चाहिए।", "新しいパスワードは現在のものと異なる必要があります。"),
    "Account credentials changed. Please log in again.": (
        "खाते के लॉगिन विवरण बदल गए हैं। कृपया फिर से लॉग इन करें।",
        "アカウントの認証情報が変更されました。再度ログインしてください。",
    ),
    "Password changed successfully. Log in again.": (
        "पासवर्ड सफलतापूर्वक बदल गया। फिर से लॉग इन करें।",
        "パスワードを変更しました。再度ログインしてください。",
    ),
}


def normalize_language(language):
    """Use English if a preference is not one of our supported codes."""
    return language if isinstance(language, str) and language in LANGUAGES else "en"


def translate(text, language="en"):
    """Translate a source string without modifying user or machine data."""
    language = normalize_language(language)
    entry = _TRANSLATIONS.get(text)
    if entry is None or language == "en":
        return text
    return entry[0] if language == "hi" else entry[1]
