from django.contrib import admin
from .models import Post, Survey, SurveyOption, SurveyVote, SurveyAnswer

class SurveyOptionInline(admin.TabularInline):
    model = SurveyOption
    extra = 2
    fields = ['text', 'order']

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'has_survey', 'survey_start_date', 'survey_end_date', 'created_at']
    list_filter = ['created_at', 'author', 'has_survey']
    search_fields = ['title', 'content']
    ordering = ['-created_at']

@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    list_display = ['question', 'post', 'allow_multiple', 'order', 'get_status', 'total_votes', 'created_at']
    list_filter = ['allow_multiple', 'created_at']
    search_fields = ['question', 'post__title']
    inlines = [SurveyOptionInline]
    ordering = ['post', 'order']
    
    def get_status(self, obj):
        status = obj.get_status()
        if status == 'active':
            return '✅ 진행 중'
        elif status == 'pending':
            return '📅 시작 예정'
        elif status == 'closed':
            return '🔒 종료됨'
        else:
            return '-'
    get_status.short_description = '상태'

@admin.register(SurveyOption)
class SurveyOptionAdmin(admin.ModelAdmin):
    list_display = ['text', 'survey', 'order', 'vote_count', 'vote_percentage']
    list_filter = ['survey']
    search_fields = ['text', 'survey__question']
    ordering = ['survey', 'order']

@admin.register(SurveyVote)
class SurveyVoteAdmin(admin.ModelAdmin):
    list_display = ['option', 'voter_ip', 'voter_name', 'voted_at']
    list_filter = ['voted_at', 'option__survey']
    search_fields = ['voter_ip', 'voter_name', 'option__text']
    ordering = ['-voted_at']

@admin.register(SurveyAnswer)
class SurveyAnswerAdmin(admin.ModelAdmin):
    list_display = ['survey', 'voter_ip', 'voter_name', 'answer_text_preview', 'answered_at']
    list_filter = ['answered_at', 'survey']
    search_fields = ['voter_ip', 'voter_name', 'answer_text', 'survey__question']
    ordering = ['-answered_at']
    
    def answer_text_preview(self, obj):
        return obj.answer_text[:50] + '...' if len(obj.answer_text) > 50 else obj.answer_text
    answer_text_preview.short_description = '답변 미리보기'
