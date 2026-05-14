from rest_framework import serializers
from .models import Mahdara


class MahdaraSerializer(serializers.ModelSerializer):
    class Meta:
        model = Mahdara
        fields = '__all__'