# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import gzip
from random import choice

import py_avataaars_no_png as pa

_RANDOM_MOUTH_TYPES = (
    pa.MouthType.DEFAULT,
    pa.MouthType.SMILE,
    pa.MouthType.TONGUE,
    pa.MouthType.TWINKLE,
)
_RANDOM_AVATAR_FIELDS = (
    list(pa.SkinColor),
    list(pa.TopType),
    list(pa.HairColor),
    list(pa.FacialHairType),
    list(pa.HairColor),  # facial hair color
    list(_RANDOM_MOUTH_TYPES),
    list(pa.EyebrowType),
    list(pa.AccessoriesType),
    list(pa.Color),  # hat color
    list(pa.ClotheType),
    list(pa.Color),  # clothe color
    list(pa.ClotheGraphicType),
)


def _gen_avatar() -> str:
    avatar = pa.PyAvataaar(
        style=pa.AvatarStyle.TRANSPARENT,
        skin_color=choice(list(pa.SkinColor)),
        hair_color=choice(list(pa.HairColor)),
        facial_hair_type=choice(list(pa.FacialHairType)),
        facial_hair_color=choice(list(pa.HairColor)),
        top_type=choice(list(pa.TopType)),
        hat_color=choice(list(pa.Color)),
        mouth_type=choice(_RANDOM_MOUTH_TYPES),
        eye_type=pa.EyesType.DEFAULT,  # choice(list(pa.EyesType))
        eyebrow_type=choice(list(pa.EyebrowType)),
        nose_type=choice(list(pa.NoseType)),
        accessories_type=choice(list(pa.AccessoriesType)),
        clothe_type=choice(list(pa.ClotheType)),
        clothe_color=choice(list(pa.Color)),
        clothe_graphic_type=choice(list(pa.ClotheGraphicType)),
    )
    return avatar.render_svg()


def get_rnd_avatar_string() -> str:
    return ",".join(str(choice(members).value) for members in _RANDOM_AVATAR_FIELDS)


def gzipped_user_avatar() -> bytes:
    return gzip.compress(str.encode(_gen_avatar()))


def str_user_avatar() -> str:
    return _gen_avatar()
