"""The one art style of the Hindi Shorts pipeline: colorful cartoon stickman and cartoon people.

The look follows the viral Hindi relationship reels on Instagram: bright, colorful, cute round-headed stickman and simple cartoon
people with big expressive eyes and thick black outlines. All the older styles (storybook, sketchbook, pencil, sepia and so on) are
removed on purpose; never add them back. Whatever art_style a package asks for, this style is used, so an old package never breaks.
Images come from Google Flow, so there is no prompt length problem: the full style description (kept word for word in 'look')
is copied unchanged at the end of every image prompt.
"""
import random


def J(a):
    return ' '.join(a)


STYLES = {}


def _add(key, name, look, character, environment, colour):
    STYLES[key] = {
        'name': name,
        'open': '',
        'close': '',
        'look': look,
        'rules': J([
            'THIS VIDEO USES THE ' + name.upper() + ' STYLE described above. Every image follows it exactly.',
            'PROMPT FORMAT: every prompt has two parts. Part 1 is the scene description, 70 to 110 words, with the subject and its look first. Part 2 is the full ART STYLE description from above, copied word for word with no changes, no shortening and no rewording, as the last part of the prompt. Never write any other style wording.',
            'CHARACTER LOOK: ' + character + ' A fixed appearance means age, face, hair, build, clothing, colours and one distinguishing feature. Every recurring character keeps the same appearance, written with the same words every time; tell different characters apart by clothing colour and one distinguishing item. Emotion comes from the big eyes, brows, posture, gesture and small cartoon symbols.',
            'ENVIRONMENTS: ' + environment + ' Use the same recurring places and objects in the same words throughout the video. When the phrase is about an object, an animal, a place, nature, time or an idea, show that directly with no person.',
            'COLOUR AND LIGHT: ' + colour + ' Show mood through colour, sky, shadow and posture, never by changing the art style.',
            'Never mention or mix in any other art style, and never ask for photorealism, 3D, pencil sketch, watercolor or paper-grain looks. Never include readable words, letters, numbers, captions, logos or watermarks.',
        ]),
    }


_add(
    'colorful_stickman',
    'Colorful Cartoon Stickman',
    'Colorful 2D cartoon illustration in the viral Instagram Hindi relationship-reel style, cute round-headed stickman and simple cartoon characters with big expressive eyes and thick clean black outlines, bright vibrant flat colors with soft shading, colorful Indian home interiors and clean simple backgrounds, exaggerated emotions with small cartoon symbols like sweat drops, hearts and sparkles, playful bold look, consistent character design, no text, logos, or watermarks.',
    'Draw cute round-headed stickman and simple cartoon people: a big round head with big expressive eyes and a simple mouth, a thin or softly rounded body, thick clean black outlines, and bright colourful clothes (saree, kurta, jeans, top, shirt) with one fixed colour per character.',
    'Make the environments colorful, clean and simple Indian everyday places (home rooms, kitchen, balcony, courtyard, living room, street) with bright flat colours and only a few easy-to-read objects, unless the narration points elsewhere.',
    'Bright vibrant flat colours with soft shading, warm cheerful lighting, and colour contrast between characters and background.',
)


def get_style(key=None):
    """Returns (key, style). An empty, unknown or 'random' key gives the one style that exists.
    Callers resolve the key once and pass the resolved key on, so one video always keeps one style."""
    k = key if key in STYLES else random.choice(sorted(STYLES))
    return k, STYLES[k]
