from django import forms
from .models import Post, Survey, SurveyOption

class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ['title', 'author', 'content']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '제목을 입력하세요'
            }),
            'author': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '작성자명을 입력하세요'
            }),
            'content': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 10,
                'placeholder': '내용을 입력하세요'
            }),
        }

# SurveyForm은 더 이상 사용하지 않음 (동적 폼으로 처리)
class SurveyForm_OLD(forms.ModelForm):
    # 설문 선택지를 동적으로 입력받기 위한 필드
    option_1 = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '선택지 1'
        })
    )
    option_2 = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '선택지 2'
        })
    )
    option_3 = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '선택지 3'
        })
    )
    option_4 = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '선택지 4'
        })
    )
    option_5 = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '선택지 5'
        })
    )
    
    class Meta:
        model = Survey
        fields = ['question', 'allow_multiple']
        widgets = {
            'question': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '설문 질문을 입력하세요'
            }),
            'allow_multiple': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }