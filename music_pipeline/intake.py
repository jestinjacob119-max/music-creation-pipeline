"""Explicit brief collection (English, Hindi, and Tamil sung lyrics); no generation and no inferred singer."""
from .contracts import require_current_brief


def collect_brief(input_fn=input):
    """Collect separate choices and require an explicit final confirmation."""
    try:
        subject = input_fn('What is the subject? ').strip()
        emotion = input_fn('What emotion should the music convey? ').strip()
        mode = input_fn('Mode (instrumental/sung/mixed): ').strip().casefold()
        if mode not in {'instrumental', 'sung', 'mixed'}:
            raise ValueError("brief['instrumental_vs_sung'] must be one of: instrumental, sung, mixed")
        vocal = ('not_applicable' if mode == 'instrumental' else
                 input_fn('Singing voice (male/female): ').strip().casefold())
        genre = input_fn('Genre or tradition: ').strip()
        language = (None if mode == 'instrumental' else
                    input_fn('Lyric language (en, hi, ta): ').strip())
        raw_range = input_fn('Duration range in seconds [240,300]: ').strip()
        interval = [float(x.strip()) for x in raw_range.split(',')] if raw_range else [240, 300]
        if len(interval) != 2:
            raise ValueError('Enter exactly two duration bounds separated by a comma')
        brief = require_current_brief({
            'schema_version': 2, 'subject': subject, 'emotion': emotion,
            'vocal_type': vocal, 'genre_or_tradition': genre,
            'instrumental_vs_sung': mode, 'lyrics_language': language,
            'duration_range': interval, 'duration': sum(interval) / 2, 'use': 'research',
        })
        summary = (f'Subject: {subject}; emotion: {emotion}; voice: {vocal}; '
                   f'genre: {genre}; mode: {mode}; language: {language}; '
                   f'duration: {interval}. Confirm these settings (yes/no): ')
        if input_fn(summary).strip().casefold() != 'yes':
            raise ValueError('Brief not confirmed; no music or saved request created')
        return brief
    except EOFError as exc:
        raise ValueError('Intake interrupted; unanswered choices are not consent') from exc
