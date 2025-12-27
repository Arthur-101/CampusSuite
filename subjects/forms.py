from django import forms
from .models import Subject, FileUpload, Comment


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ['name', 'description', 'upload_permission']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Enter subject name'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'placeholder': 'Describe this subject...',
                'rows': 3
            }),
            'upload_permission': forms.RadioSelect(attrs={
                'class': 'form-radio-group'
            }),
        }
        labels = {
            'upload_permission': 'Who can upload files'
        }


class SubjectSettingsForm(forms.ModelForm):
    """Form for subject settings page"""
    class Meta:
        model = Subject
        fields = ['name', 'description', 'upload_permission', 'allow_comments', 'is_archived']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input'}),
            'description': forms.Textarea(attrs={'class': 'form-input', 'rows': 3}),
            'upload_permission': forms.RadioSelect(attrs={'class': 'form-radio-group'}),
            'allow_comments': forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
            'is_archived': forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
        }
        labels = {
            'upload_permission': 'Who can upload files',
            'allow_comments': 'Allow comments on files',
            'is_archived': 'Archive this subject',
        }


class FileUploadForm(forms.ModelForm):
    class Meta:
        model = FileUpload
        fields = ['file', 'title', 'description']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Enter post title'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'placeholder': 'Write your content here...',
                'rows': 4
            }),
            'file': forms.FileInput(attrs={
                'class': 'form-input',
                'accept': '*/*'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['file'].required = False  # File is optional


class FileEditForm(forms.ModelForm):
    """Form for editing file details"""
    class Meta:
        model = FileUpload
        fields = ['title', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'description': forms.Textarea(attrs={'class': 'form-input', 'rows': 3}),
        }


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['content', 'image']
        widgets = {
            'content': forms.Textarea(attrs={
                'class': 'form-input',
                'placeholder': 'Write a comment...',
                'rows': 2
            }),
            'image': forms.FileInput(attrs={
                'class': 'form-input',
                'accept': 'image/*,.gif'
            }),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        content = cleaned_data.get('content', '').strip()
        image = cleaned_data.get('image')
        
        if not content and not image:
            raise forms.ValidationError('Please provide either text or an image.')
        
        return cleaned_data

