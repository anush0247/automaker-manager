from django import forms

from .models import Plant, Shift, Shop


class PlantForm(forms.ModelForm):
    class Meta:
        model = Plant
        fields = ["name", "code", "city", "country", "daily_capacity", "manager", "is_active"]


class ShopForm(forms.ModelForm):
    class Meta:
        model = Shop
        fields = ["plant", "name", "shop_type", "supervisor"]


class ShiftForm(forms.ModelForm):
    class Meta:
        model = Shift
        fields = ["plant", "name", "start_time", "end_time"]
        widgets = {
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }
