from django import forms


class MultipleInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        if len(files) > 10:
            raise forms.ValidationError('Tối đa 10 tài liệu mỗi lần.')
        return [super(MultipleFileField, self).clean(item, initial) for item in files]


class UploadForm(forms.Form):
    files = MultipleFileField(label='Tài liệu', widget=MultipleInput(attrs={
        'onchange': "this.setCustomValidity(this.files.length > 10 ? 'Chỉ được tải tối đa 10 tệp mỗi lần. Hãy chia nhỏ lượt tải.' : ''); this.reportValidity();",
    }), help_text='Tối đa 10 tệp mỗi lần, 10 MB mỗi tệp.')
