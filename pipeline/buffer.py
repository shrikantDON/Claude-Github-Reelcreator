"""Buffer publishing: posts the video to every channel connected to the Buffer account.

Only BUFFER_TOKEN (a GitHub Secret) is needed. No channel ids: the channels are read from Buffer on every run, across all of the
account's organizations, and the video is scheduled on each one. The token is never logged: every message that leaves this module is
passed through redact().

YouTube, Instagram and Facebook get their reel/video settings. Any other connected channel (TikTok, LinkedIn, ...) gets a plain video post;
if Buffer refuses it, that is only a warning.

Thumbnail: Buffer's API rejects a custom thumbnail image on a video (thumbnailUrl), so the renderer puts the thumbnail at the very end of the
video (pipeline/thumb_frame.py) and publish() takes the position of that frame in milliseconds. It is sent as the video asset's
metadata.thumbnailOffset. It is only sent to Instagram; when Buffer refuses it, the same post is made again without it, with a warning.
"""
import datetime
import json
import os
import time

import requests

API_URL = 'https://api.buffer.com'
NL = chr(10)
# A failure on these makes the run fail; any other channel only gives a warning.
MAIN_SERVICES = ('youtube', 'instagram')


def log(*a):
    print('[buffer]', *a, flush=True)


def _token():
    t = os.environ.get('BUFFER_TOKEN', '').strip()
    if not t:
        raise RuntimeError('BUFFER_TOKEN is not set (add it as a GitHub Actions secret)')
    return t


def redact(text):
    t = os.environ.get('BUFFER_TOKEN', '').strip()
    text = str(text)
    return text.replace(t, '***') if t else text


def call(query, token=None, tries=3):
    """One Buffer GraphQL request. Retries temporary failures (HTTP 429/5xx, network errors)."""
    token = token or _token()
    last = ''
    for i in range(tries):
        try:
            r = requests.post(API_URL, headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},
                              data=json.dumps({'query': query}), timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                last = 'HTTP ' + str(r.status_code)
            else:
                try:
                    body = r.json()
                except Exception:  # noqa
                    raise RuntimeError('Buffer HTTP ' + str(r.status_code) + ': ' + redact(r.text[:200]))
                if body.get('errors'):
                    raise RuntimeError('Buffer error: ' + redact(json.dumps(body['errors'], ensure_ascii=False))[:400])
                if r.status_code != 200:
                    raise RuntimeError('Buffer HTTP ' + str(r.status_code))
                return body.get('data') or {}
        except requests.RequestException as e:
            last = 'network error: ' + redact(e)[:150]
        if i < tries - 1:
            time.sleep(5 * (i + 1))
    raise RuntimeError('Buffer is not reachable (' + last + ')')


def cap_tags(text, n):
    """The description ends with a hashtag line. YouTube gets all of them; the other channels the first n."""
    i = text.rfind(NL + NL)
    if i < 0:
        return text
    tail = text[i + 2:].strip().split()
    if not tail or not all(t[:1] == '#' for t in tail):
        return text
    return text[:i] + NL + NL + ' '.join(tail[:n])


def list_channels(token=None):
    """Every channel connected to the Buffer account, across all of its organizations."""
    orgs = call('query { account { organizations { id } } }', token)
    out, seen = [], set()
    for o in (orgs.get('account') or {}).get('organizations') or []:
        data = call('query { channels(input: { organizationId: ' + json.dumps(o['id']) + ' }) { id name service } }', token)
        for c in data.get('channels') or []:
            if c.get('id') and c['id'] not in seen:
                seen.add(c['id'])
                out.append(c)
    return out


def _metadata(service, title):
    """Per-service post settings; empty for a service without special settings."""
    if service == 'youtube':
        return 'youtube: { title: ' + json.dumps(title, ensure_ascii=False) + ', categoryId: "22" }'
    if service == 'instagram':
        return 'instagram: { type: reel, shouldShareToFeed: true }'
    if service == 'facebook':
        return 'facebook: { type: reel }'
    return ''


def _create_post(token, channel_id, text, due_at, video_url, metadata, thumb_offset=0):
    video = 'url: ' + json.dumps(video_url)
    if thumb_offset:
        video += ', metadata: { thumbnailOffset: ' + str(int(thumb_offset)) + ' }'
    meta = (', metadata: { ' + metadata + ' }') if metadata else ''
    q = ('mutation { createPost(input: { text: ' + json.dumps(text, ensure_ascii=False) + ', channelId: ' + json.dumps(channel_id) +
         ', schedulingType: automatic, mode: customScheduled, dueAt: ' + json.dumps(due_at) +
         ', assets: [{ video: { ' + video + ' } }]' + meta +
         ' }) { ... on PostActionSuccess { post { id dueAt status } } ... on MutationError { message } } }')
    res = call(q, token)
    cp = res.get('createPost') or {}
    if cp.get('message'):
        raise RuntimeError(str(cp['message']))
    return (cp.get('post') or {}).get('id')


def _post(token, name, channel_id, text, due_at, video_url, metadata, thumb_offset, out):
    """With the thumbnail offset first; when Buffer does not take it, the same post again without it (plus a warning)."""
    try:
        return _create_post(token, channel_id, text, due_at, video_url, metadata, thumb_offset)
    except Exception as e:  # noqa
        if not thumb_offset:
            raise
        out['warnings'].append(name + ': thumbnail offset not accepted (' + redact(e)[:150] + '), posted without it')
        log(name + ': thumbnail offset not accepted, posting without it')
        return _create_post(token, channel_id, text, due_at, video_url, metadata, 0)


def due_at(seconds=60):
    d = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=seconds)
    return d.strftime('%Y-%m-%dT%H:%M:%S.') + '%03dZ' % (d.microsecond // 1000)


def publish(video_url, title, description, thumbnail_offset_ms=0):
    """Schedule the video on every channel connected to the Buffer account.

    thumbnail_offset_ms: position of the thumbnail frame in the video (the end frame added by pipeline/thumb_frame.py), 0 = none.
    Sent to Instagram only.
    Returns {'results': [...], 'errors': [...], 'warnings': [...], 'post_ids': {channel label: post id}}.
    'errors' lists YouTube / Instagram failures (the run fails on them); any other channel failing is a warning."""
    token = _token()
    channels = list_channels(token)
    if not channels:
        raise RuntimeError('No channel is connected to this Buffer account')
    log('channels: ' + ', '.join(str(c.get('service')) + ':' + str(c.get('name')) for c in channels))
    title = str(title)[:100]
    due = due_at(60)
    out = {'results': [], 'errors': [], 'warnings': [], 'post_ids': {}}
    short = cap_tags(title + NL + NL + description, 5)
    for c in channels:
        service = str(c.get('service') or '').lower()
        name = (service.capitalize() or 'Channel') + ' (' + str(c.get('name') or c['id']) + ')'
        text = description if service == 'youtube' else short
        offset = int(thumbnail_offset_ms or 0) if service == 'instagram' else 0
        try:
            pid = _post(token, name, c['id'], text, due, video_url, _metadata(service, title), offset, out)
            out['results'].append(name + ' scheduled')
            out['post_ids'][name] = pid
            log(name + ' scheduled')
        except Exception as e:  # noqa
            bucket = out['errors'] if service in MAIN_SERVICES else out['warnings']
            bucket.append(name + ': ' + redact(e)[:300])
            log(name + ' failed: ' + redact(e)[:200])
    return out
