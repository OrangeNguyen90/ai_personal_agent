from django import forms
from django.conf import settings


class MultipleInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Validate each uploaded file and keep browser/server limits in sync."""

    @property
    def max_files(self):
        return settings.DATA_UPLOAD_MAX_NUMBER_FILES

    @property
    def max_bytes(self):
        return settings.DOCUMENT_MAX_BYTES

    def clean(self, data, initial=None):
        if not data:
            super().clean(None, initial)
            return []

        files = data if isinstance(data, (list, tuple)) else [data]
        if len(files) > self.max_files:
            raise forms.ValidationError(
                f'Chỉ được tải tối đa {self.max_files} tệp mỗi lần. '
                'Hãy chia nhỏ thành nhiều lượt tải.'
            )

        cleaned_files = []
        for uploaded_file in files:
            cleaned = super().clean(uploaded_file, None)
            if cleaned is None:
                raise forms.ValidationError('Tệp không hợp lệ.')
            if cleaned.size > self.max_bytes:
                max_mb = self.max_bytes / 1_000_000
                raise forms.ValidationError(
                    f'Mỗi tệp không được vượt quá {max_mb:g} MB.'
                )
            cleaned_files.append(cleaned)
        return cleaned_files


class UploadForm(forms.Form):
    files = MultipleFileField(
        label='Tài liệu',
        widget=MultipleInput(attrs={
            'accept': '.pdf,.docx,.xlsx,.txt,.jpg,.jpeg,.png',
        }),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        max_files = settings.DATA_UPLOAD_MAX_NUMBER_FILES
        max_bytes = settings.DOCUMENT_MAX_BYTES
        max_mb = max_bytes / 1_000_000
        self.fields['files'].help_text = (
            f'Tối đa {max_files} tệp mỗi lần, {max_mb:g} MB mỗi tệp. '
            'Định dạng hỗ trợ: PDF, DOCX, XLSX, TXT, JPG, JPEG, PNG.'
        )
        self.fields['files'].widget.attrs['onchange'] = (
            "const max = " + str(max_files) + "; const maxBytes = " + str(max_bytes) + "; "
            "this.setCustomValidity(this.files.length > max "
            "? `Chỉ được tải tối đa ${max} tệp mỗi lần. Hãy chia nhỏ lượt tải.` "
            ": [...this.files].some(file => file.size > maxBytes) "
            "? `Mỗi tệp không được vượt quá " + str(max_mb) + " MB.` : ''); this.reportValidity();"
        )
