from urllib.parse import urlsplit

from django import forms

from .models import SellerProfile, SOCIAL_NETWORKS
from .cover_validation import validate_cover


class SellerProfileForm(forms.ModelForm):
    class Meta:
        model = SellerProfile
        fields = ["avatar", "avatar_x", "avatar_y", "avatar_zoom", "cover", "display_name", "nickname", "description", "youtube", "telegram", "twitch", "vk"]
        widgets = {
            "avatar": forms.FileInput(attrs={"accept": "image/*", "class": "visually-hidden"}),
            "cover": forms.FileInput(attrs={"accept": ".jpg,.jpeg,.png,.webp,.mp4,.webm"}),
            "description": forms.Textarea(attrs={"rows": 4}),
            "avatar_x": forms.NumberInput(attrs={"type": "range", "min": 0, "max": 100, "step": "any"}),
            "avatar_y": forms.NumberInput(attrs={"type": "range", "min": 0, "max": 100, "step": "any"}),
            "avatar_zoom": forms.NumberInput(attrs={"type": "range", "min": 1, "max": 3, "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name in ("avatar_x", "avatar_y", "avatar_zoom"):
                field.widget.attrs["class"] = "avatar-crop-control"
            elif name != "avatar":
                field.widget.attrs["class"] = "dark-control"
        for field, label, _, _ in SOCIAL_NETWORKS:
            self.fields[field].widget.attrs["placeholder"] = f"Ссылка на ваш {label}"

    def clean(self):
        data = super().clean()
        for field, label, _, domains in SOCIAL_NETWORKS:
            if not data.get(field):
                continue
            url = urlsplit(data[field])
            host = (url.hostname or "").lower()
            if url.scheme not in ("http", "https") or url.username or url.password or not any(
                host == domain or host.endswith("." + domain) for domain in domains
            ):
                self.add_error(field, f"Введите ссылку на {label}.")
        return data

    def clean_cover(self):
        cover = self.cleaned_data.get("cover")
        if cover and not getattr(cover, "_committed", False):
            self.instance.cover_kind = validate_cover(cover)
        return cover
