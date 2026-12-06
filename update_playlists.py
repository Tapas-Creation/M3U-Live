import urllib.request
import urllib.error
import urllib.parse
import os
from datetime import datetime

# ১. আপনার প্রথম গিটহাবের ফাইলের Raw Link
RAW_URL_1 = "https://raw.githubusercontent.com/Tapas-Creation/M3U-Live/refs/heads/main/Auto%20Update/Images/Delete/Delete.m3u"

# ২. আপনার দ্বিতীয় গিটহাবের ফাইলের Raw Link
RAW_URL_2 = "https://raw.githubusercontent.com/shidul100/Iptv/refs/heads/main/playlist.m3u"

# ৩. আপনার তৃতীয় (নতুন) গিটহাবের ফাইলের Raw Link (এখানে আপনার নতুন M3U লিংক বসান)
RAW_URL_3 = "https://raw.githubusercontent.com/saeidrahmanbd/BDIX-IPTV/refs/heads/main/IPTV-Playlist.m3u"

# নতুন ফাইলটি Supabase-এ পাঠাতে চাইলে True করুন, না চাইলে False রাখুন
UPLOAD_NEW_TO_SUPABASE = True

# যে ক্যাটাগরি ও তার চ্যানেলগুলো বাদ দিতে চান (কেস-ইনসেন্সিটিভ ম্যাচ হবে)
EXCLUDED_CATEGORIES = {"ব্যাকআপ", "ব্যাকআপ ক্যাটাগরি", "backup"}

# ৪. গন্তব্য ফোল্ডারের নাম (গিটহাব ও সুপাবেসের জন্য)
TARGET_FOLDER = "Auto Update"
FILE_NAME_1 = "playlist_one.m3u"
FILE_NAME_2 = "playlist_two.m3u"
FILE_NAME_3 = "auto_update.m3u"

# ৫. Supabase স্টোরেজ কনফিগারেশন
SUPABASE_URL = "https://liljnnprtqwoimmsjuhy.supabase.co"
SUPABASE_KEY = "sb_publishable_1HibJOEynpqyB-xuwZnruw_CvwaA3Dd"
BUCKET_NAME = "IPTV-Network"


def upload_bytes_to_supabase(file_content_bytes, file_name):
    try:
        folder_encoded = urllib.parse.quote(TARGET_FOLDER)
        file_encoded = urllib.parse.quote(file_name)

        upload_url = f"{SUPABASE_URL}/storage/v1/object/{BUCKET_NAME}/{folder_encoded}/{file_encoded}"

        req = urllib.request.Request(
            upload_url,
            data=file_content_bytes,
            headers={
                'apikey': SUPABASE_KEY,
                'Authorization': f'Bearer {SUPABASE_KEY}',
                'Content-Type': 'audio/x-mpegurl',
                'x-upsert': 'true'  # Supabase-এ আগের ফাইল থাকলে সরাসরি ওভাররাইট বা রিপ্লেস করবে
            },
            method='POST'
        )

        with urllib.request.urlopen(req, timeout=30) as response:
            print(f"Successfully uploaded the exact edited file '{file_name}' to Supabase Storage inside '{TARGET_FOLDER}'!")
            return True
    except urllib.error.HTTPError as e:
        error_message = e.read().decode('utf-8', errors='ignore')
        print(f"HTTP Error uploading to Supabase ({file_name}): {e.code} - {error_message}")
        return False
    except Exception as e:
        print(f"Error uploading to Supabase ({file_name}): {e}")
        return False


def _extract_group_title(extinf_line):
    marker = 'group-title="'
    idx = extinf_line.lower().find(marker)
    if idx == -1:
        return ""
    start = idx + len(marker)
    end = extinf_line.find('"', start)
    if end == -1:
        return ""
    return extinf_line[start:end].strip().lower()


def filter_excluded_categories(lines, excluded_set):
    filtered_lines = []
    skip_current_entry = False

    for line in lines:
        stripped = line.strip()
        if line.startswith("#EXTINF"):
            group_title = _extract_group_title(line)
            skip_current_entry = group_title in excluded_set
            if not skip_current_entry:
                filtered_lines.append(line)
        elif skip_current_entry:
            # বাদ পড়া #EXTINF-এর পরবর্তী #EXTVLCOPT / #KODIPROP বা স্ট্রিম URL লাইনগুলো স্কিপ করা হচ্ছে
            # নতুন কোনো #EXTINF বা #EXTGRP শুরু হলে পরের লুপে তা আলাদাভাবে চেক হবে
            if stripped.startswith("#EXTGRP"):
                skip_current_entry = False
            continue
        else:
            filtered_lines.append(line)

    return filtered_lines


def process_and_sync(url, save_path, file_name, playlist_title, upload_to_supabase=True, exclude_categories=None):
    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            content_bytes = response.read()

        text_content = content_bytes.decode('utf-8', errors='ignore')

        lines = text_content.splitlines()
        channel_lines = []
        skip_header = True

        for line in lines:
            if line.startswith("#EXTINF") or line.startswith("#EXTGRP"):
                skip_header = False
            if not skip_header:
                channel_lines.append(line)

        if not channel_lines and len(lines) > 3:
            channel_lines = lines[3:]
        elif not channel_lines:
            channel_lines = lines

        if exclude_categories:
            channel_lines = filter_excluded_categories(channel_lines, exclude_categories)

        clean_content = "\n".join(channel_lines)

        current_time = datetime.now().strftime("%I:%M %p %d-%m-%Y")

        custom_header = f"""#EXTM3U
#PLAYLIST: {playlist_title}
#EXTENC: UTF-8

# Playlist Name: {playlist_title}
# Last Update: {current_time}
# Website: https://tapas-iptv.github.io/IPTV-Network.com/
# Facebook Page: www.facebook.com/iptvnetworkbd

"""

        # ফাইনাল এডিটেড ফাইল কনটেন্ট তৈরি
        final_content = custom_header + clean_content
        final_content_bytes = final_content.encode('utf-8')

        # ১. গিটহাবের লোকাল ফোল্ডারে ফাইলটি সেভ করা
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(final_content)
        print(f"Saved locally to GitHub folder: {save_path}")

        # ২. প্রয়োজন অনুযায়ী Supabase-এর 'Auto Update' ফোল্ডারে পাঠানো
        if upload_to_supabase:
            upload_bytes_to_supabase(final_content_bytes, file_name)
        else:
            print(f"Skipped Supabase upload for '{file_name}' (GitHub only).")

        return True
    except Exception as e:
        print(f"Error processing {url}: {e}")
        return False


if __name__ == "__main__":
    os.makedirs(TARGET_FOLDER, exist_ok=True)

    path_1 = os.path.join(TARGET_FOLDER, FILE_NAME_1)
    path_2 = os.path.join(TARGET_FOLDER, FILE_NAME_2)
    path_3 = os.path.join(TARGET_FOLDER, FILE_NAME_3)

    print("Processing Playlist One...")
    process_and_sync(RAW_URL_1, path_1, FILE_NAME_1, "IPTV-NETWORK - Playlist One", upload_to_supabase=True)

    print("Processing Playlist Two...")
    process_and_sync(RAW_URL_2, path_2, FILE_NAME_2, "IPTV-NETWORK - Playlist Two", upload_to_supabase=True)

    print("Processing Auto Update...")
    process_and_sync(
        RAW_URL_3,
        path_3,
        FILE_NAME_3,
        "IPTV-NETWORK - Auto Update",
        upload_to_supabase=UPLOAD_NEW_TO_SUPABASE,
        exclude_categories=EXCLUDED_CATEGORIES
    )

    print("All GitHub and Supabase sync processes completed.")
