from django import forms
from .models import Task, UserMemory


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['title', 'status', 'due_at']
        labels = {'title': 'Công việc', 'status': 'Trạng thái', 'due_at': 'Hạn hoàn thành'}
        widgets = {'due_at': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'})}


class MemoryForm(forms.ModelForm):
    class Meta:
        model = UserMemory
        fields = ['content', 'expires_at']
        labels = {'content': 'Thông tin cần ghi nhớ', 'expires_at': 'Hết hạn (không bắt buộc)'}
        widgets = {
            'content': forms.Textarea(attrs={'rows': 3}),
            'expires_at': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
        }

