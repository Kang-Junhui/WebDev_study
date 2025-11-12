from django.db import models
from django.utils import timezone

class Post(models.Model):
    title = models.CharField(max_length=200, verbose_name='제목')
    author = models.CharField(max_length=50, verbose_name='작성자')
    content = models.TextField(verbose_name='내용')
    created_at = models.DateTimeField(default=timezone.now, verbose_name='작성일')
    has_survey = models.BooleanField(default=False, verbose_name='설문조사 포함')
    likes_count = models.IntegerField(default=0, verbose_name='좋아요 수')
    survey_start_date = models.DateTimeField(null=True, blank=True, verbose_name='설문 시작일')
    survey_end_date = models.DateTimeField(null=True, blank=True, verbose_name='설문 종료일')
    allow_revote = models.BooleanField(default=False, verbose_name='투표 수정 허용')
    anonymous_vote = models.BooleanField(default=True, verbose_name='익명 투표')
    
    class Meta:
        ordering = ['-created_at']  # 최신순 정렬
        verbose_name = '게시글'
        verbose_name_plural = '게시글'
    
    def __str__(self):
        return self.title
    
    def is_survey_active(self):
        """설문조사가 활성 상태인지 확인"""
        if not self.has_survey:
            return False
        
        now = timezone.now()
        
        # 시작일이 설정되어 있고 아직 시작 전이면 False
        if self.survey_start_date and now < self.survey_start_date:
            return False
        
        # 종료일이 설정되어 있고 이미 종료되었으면 False
        if self.survey_end_date and now > self.survey_end_date:
            return False
        
        return True
    
    def get_survey_status(self):
        """설문조사 상태 반환"""
        if not self.has_survey:
            return None
        
        now = timezone.now()
        
        if self.survey_start_date and now < self.survey_start_date:
            return 'pending'
        elif self.survey_end_date and now > self.survey_end_date:
            return 'closed'
        else:
            return 'active'


class Survey(models.Model):
    QUESTION_TYPE_CHOICES = [
        ('multiple_choice', '객관식 (단일선택)'),
        ('checkbox', '체크박스 (복수선택)'),
        ('dropdown', '드롭다운'),
        ('linear_scale', '선형 배율'),
        ('rating', '등급'),
        ('short_answer', '단답형'),
        ('long_answer', '장문형'),
    ]
    
    RATING_ICON_CHOICES = [
        ('star', '⭐ 별'),
        ('heart', '❤️ 하트'),
        ('thumbs_up', '👍 좋아요'),
    ]
    
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='surveys', verbose_name='게시글')
    question = models.CharField(max_length=500, verbose_name='질문')
    question_type = models.CharField(max_length=20, choices=QUESTION_TYPE_CHOICES, default='multiple_choice', verbose_name='질문 유형')
    is_required = models.BooleanField(default=True, verbose_name='필수 응답')
    created_at = models.DateTimeField(default=timezone.now, verbose_name='생성일')
    order = models.IntegerField(default=0, verbose_name='순서')
    
    # 선형 배율 관련 필드
    scale_min = models.IntegerField(null=True, blank=True, verbose_name='최소값 (0 또는 1)')
    scale_max = models.IntegerField(null=True, blank=True, verbose_name='최대값 (2-10)')
    scale_min_label = models.CharField(max_length=100, null=True, blank=True, verbose_name='최소값 라벨')
    scale_max_label = models.CharField(max_length=100, null=True, blank=True, verbose_name='최대값 라벨')
    
    # 등급 관련 필드
    rating_max = models.IntegerField(null=True, blank=True, verbose_name='등급 최대값 (3-10)')
    rating_icon = models.CharField(max_length=20, null=True, blank=True, choices=RATING_ICON_CHOICES, verbose_name='등급 아이콘')
    
    class Meta:
        ordering = ['order']
        verbose_name = '설문조사'
        verbose_name_plural = '설문조사'
    
    def __str__(self):
        return self.question
    
    def total_votes(self):
        """전체 투표/응답 수"""
        if self.question_type in ['multiple_choice', 'checkbox', 'dropdown']:
            # 객관식/체크박스/드롭다운: 투표한 사람 수 (중복 제거)
            return SurveyVote.objects.filter(option__survey=self).values('voter_ip').distinct().count()
        else:
            # 주관식: 답변 수
            return self.answers.count()
    
    def is_active(self):
        """설문조사가 활성 상태인지 확인 (Post의 설문 기간 사용)"""
        return self.post.is_survey_active()
    
    def get_status(self):
        """설문조사 상태 반환 (Post의 설문 상태 사용)"""
        return self.post.get_survey_status()
    



class SurveyOption(models.Model):
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='options', verbose_name='설문조사')
    text = models.CharField(max_length=200, verbose_name='선택지')
    order = models.IntegerField(default=0, verbose_name='순서')
    
    class Meta:
        ordering = ['order']
        verbose_name = '설문 선택지'
        verbose_name_plural = '설문 선택지'
    
    def __str__(self):
        return self.text
    
    def vote_count(self):
        """이 선택지의 투표 수"""
        return self.votes.count()
    
    def vote_percentage(self):
        """투표 비율 계산"""
        total = self.survey.total_votes()
        if total == 0:
            return 0
        return round((self.vote_count() / total) * 100, 1)


class SurveyVote(models.Model):
    option = models.ForeignKey(SurveyOption, on_delete=models.CASCADE, related_name='votes', verbose_name='선택지')
    voter_ip = models.GenericIPAddressField(verbose_name='투표자 IP')
    voter_name = models.CharField(max_length=50, null=True, blank=True, verbose_name='투표자 이름')
    voted_at = models.DateTimeField(default=timezone.now, verbose_name='투표일시')
    
    class Meta:
        verbose_name = '설문 투표'
        verbose_name_plural = '설문 투표'
        # IP당 설문조사별로 한 번만 투표 가능 (복수선택 허용 시 여러 선택지 가능)
    
    def __str__(self):
        if self.voter_name:
            return f"{self.option.text} - {self.voter_name}"
        return f"{self.option.text} - {self.voter_ip}"


class SurveyAnswer(models.Model):
    """주관식 답변 모델 (단답형, 장문형)"""
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='answers', verbose_name='설문')
    voter_ip = models.GenericIPAddressField(verbose_name='응답자 IP')
    voter_name = models.CharField(max_length=50, null=True, blank=True, verbose_name='응답자 이름')
    answer_text = models.TextField(verbose_name='답변 내용')
    answered_at = models.DateTimeField(default=timezone.now, verbose_name='응답일시')
    
    class Meta:
        verbose_name = '설문 답변'
        verbose_name_plural = '설문 답변'
    
    def __str__(self):
        if self.voter_name:
            return f"{self.survey.question} - {self.voter_name}"
        return f"{self.survey.question} - {self.voter_ip}"
