"""
Template filters for embedding external content like YouTube videos.
"""
import re
from django import template
from django.utils.safestring import mark_safe
from django.utils.html import escape

register = template.Library()


def get_youtube_video_id(url):
    """Extract YouTube video ID from various URL formats."""
    # Standard YouTube URL: https://www.youtube.com/watch?v=VIDEO_ID
    match = re.search(r'youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})', url)
    if match:
        return match.group(1)
    
    # Short YouTube URL: https://youtu.be/VIDEO_ID
    match = re.search(r'youtu\.be/([a-zA-Z0-9_-]{11})', url)
    if match:
        return match.group(1)
    
    # Embed URL: https://www.youtube.com/embed/VIDEO_ID
    match = re.search(r'youtube\.com/embed/([a-zA-Z0-9_-]{11})', url)
    if match:
        return match.group(1)
    
    return None


def create_youtube_embed(video_id):
    """Create responsive YouTube embed HTML."""
    # Using youtube-nocookie.com for privacy mode and better localhost compatibility
    return f'''<div class="embed-container youtube-embed">
<iframe src="https://www.youtube-nocookie.com/embed/{video_id}" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
</div>'''


@register.filter(name='embedify')
def embedify(value):
    """
    Convert YouTube URLs in HTML content to embedded video players.
    
    Handles:
    - Plain text YouTube URLs
    - YouTube URLs that are already in anchor tags (replaces the anchor with embed)
    """
    if not value:
        return value
    
    result = str(value)
    
    # Pattern to find YouTube URLs in anchor tags: <a ...href="youtube-url"...>text</a>
    anchor_youtube_pattern = re.compile(
        r'<a[^>]*href=["\']?(https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([a-zA-Z0-9_-]{11})[^"\'<>]*)["\']?[^>]*>.*?</a>',
        re.IGNORECASE | re.DOTALL
    )
    
    def replace_anchor_youtube(match):
        video_id = match.group(2)
        if video_id:
            return create_youtube_embed(video_id)
        return match.group(0)
    
    result = anchor_youtube_pattern.sub(replace_anchor_youtube, result)
    
    # Pattern to find plain YouTube URLs (not in href attributes)
    # We need to avoid matching URLs that are already in src="" (our embeds)
    plain_youtube_patterns = [
        # youtube.com/watch?v=
        re.compile(r'(?<!href=["\'])(?<!src=["\'])(https?://(?:www\.)?youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})[^\s<>"\']*)', re.IGNORECASE),
        # youtu.be/
        re.compile(r'(?<!href=["\'])(?<!src=["\'])(https?://youtu\.be/([a-zA-Z0-9_-]{11})[^\s<>"\']*)', re.IGNORECASE),
    ]
    
    for pattern in plain_youtube_patterns:
        def make_replacer(p):
            def replace_plain_youtube(match):
                video_id = match.group(2)
                if video_id:
                    return create_youtube_embed(video_id)
                return match.group(0)
            return replace_plain_youtube
        
        result = pattern.sub(make_replacer(pattern), result)
    
    return mark_safe(result)


@register.filter(name='linkify')
def linkify(value):
    """
    Convert plain URLs in text to clickable links.
    Excludes URLs that are already in anchor tags.
    """
    if not value:
        return value
    
    # Pattern for URLs not in href or src attributes
    url_pattern = re.compile(r'(?<!href=["\'])(?<!src=["\'])(https?://[^\s<>"\']+)')
    
    def replace_url(match):
        url = match.group(1)
        # Don't linkify YouTube URLs (they should be embedded)
        if get_youtube_video_id(url):
            return url
        return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{url}</a>'
    
    result = url_pattern.sub(replace_url, value)
    return mark_safe(result)
