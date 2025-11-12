from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from .models import Post, Survey, SurveyOption, SurveyVote, SurveyAnswer
from .forms import PostForm

def get_client_ip(request):
    """클라이언트 IP 주소 가져오기"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def index(request):
    """메인 페이지 - 게시글 목록 표시"""
    posts = Post.objects.all()
    return render(request, 'board/index.html', {'posts': posts})

def detail(request, post_id):
    """게시글 상세 페이지"""
    post = get_object_or_404(Post, pk=post_id)
    surveys = post.surveys.all() if post.has_survey else []
    
    # 전체 설문에 대해 이미 투표했는지 확인
    voter_ip = get_client_ip(request)
    has_voted = False
    user_votes = []  # 사용자가 투표한 옵션 ID 리스트
    user_answers = {}  # 사용자가 작성한 주관식 답변 {survey_id: answer_text}
    voter_name = None  # 실명 투표인 경우 기존 투표자 이름
    
    if surveys:
        # 객관식 투표 확인
        has_voted_multiple_choice = SurveyVote.objects.filter(
            option__survey__post=post,
            voter_ip=voter_ip
        ).exists()
        
        # 주관식 답변 확인
        has_answered_subjective = SurveyAnswer.objects.filter(
            survey__post=post,
            voter_ip=voter_ip
        ).exists()
        
        has_voted = has_voted_multiple_choice or has_answered_subjective
        
        # 재투표 허용이고 이미 투표했다면 기존 투표/답변 가져오기
        if has_voted and post.allow_revote and post.is_survey_active():
            # 객관식 투표한 옵션 ID 리스트
            voted_option_ids = list(SurveyVote.objects.filter(
                option__survey__post=post,
                voter_ip=voter_ip
            ).values_list('option_id', flat=True))
            user_votes = voted_option_ids
            
            # 주관식 답변 가져오기
            subjective_answers = SurveyAnswer.objects.filter(
                survey__post=post,
                voter_ip=voter_ip
            )
            for answer in subjective_answers:
                user_answers[answer.survey.id] = answer.answer_text
            
            # 실명 투표인 경우 투표자 이름 가져오기
            if not post.anonymous_vote:
                first_vote = SurveyVote.objects.filter(
                    option__survey__post=post,
                    voter_ip=voter_ip
                ).first()
                if first_vote:
                    voter_name = first_vote.voter_name
                else:
                    # 주관식만 있는 경우
                    first_answer = SurveyAnswer.objects.filter(
                        survey__post=post,
                        voter_ip=voter_ip
                    ).first()
                    if first_answer:
                        voter_name = first_answer.voter_name
    
    # 선형 배율 결과 데이터 준비
    scale_results = {}
    for survey in surveys:
        if survey.question_type == 'linear_scale':
            results = {}
            for i in range(survey.scale_min, survey.scale_max + 1):
                count = survey.answers.filter(answer_text=str(i)).count()
                results[i] = count
            scale_results[survey.id] = results
    
    # 등급 결과 데이터 준비
    rating_results = {}
    for survey in surveys:
        if survey.question_type == 'rating':
            answers = survey.answers.all()
            if answers:
                total = sum(int(answer.answer_text) for answer in answers)
                count = len(answers)
                average = total / count if count > 0 else 0
                rating_results[survey.id] = {
                    'average': average,
                    'count': count
                }
    
    return render(request, 'board/detail.html', {
        'post': post,
        'surveys': surveys,
        'has_voted': has_voted,
        'user_votes': user_votes,
        'user_answers': user_answers,
        'voter_name': voter_name,
        'scale_results': scale_results,
        'rating_results': rating_results,
    })

def write(request):
    """글쓰기 페이지 - 다중 질문 및 동적 선택지 지원"""
    if request.method == 'POST':
        form = PostForm(request.POST)
        has_survey = request.POST.get('has_survey') == 'on'
        
        if form.is_valid():
            try:
                with transaction.atomic():
                    # 게시글 저장
                    post = form.save(commit=False)
                    post.has_survey = has_survey
                    
                    # 설문조사가 있으면 날짜 및 재투표 설정
                    if has_survey:
                        start_date = request.POST.get('survey_start_date')
                        end_date = request.POST.get('survey_end_date')
                        post.survey_start_date = start_date if start_date else None
                        post.survey_end_date = end_date if end_date else None
                        post.allow_revote = request.POST.get('allow_revote') == 'on'
                        post.anonymous_vote = request.POST.get('anonymous_vote') == 'on'
                    
                    post.save()
                    
                    # 설문조사 질문들 저장
                    if has_survey:
                        # 질문 개수 확인
                        question_count = int(request.POST.get('question_count', 0))
                        
                        for q_idx in range(question_count):
                            question_text = request.POST.get(f'question_{q_idx}')
                            question_type = request.POST.get(f'question_type_{q_idx}', 'multiple_choice')
                            is_required = request.POST.get(f'is_required_{q_idx}') == 'on'
                            
                            if question_text and question_text.strip():
                                # 선형 배율 설정 가져오기
                                scale_min = None
                                scale_max = None
                                scale_min_label = None
                                scale_max_label = None
                                rating_max = None
                                rating_icon = None
                                
                                if question_type == 'linear_scale':
                                    scale_min = request.POST.get(f'scale_min_{q_idx}')
                                    scale_max = request.POST.get(f'scale_max_{q_idx}')
                                    scale_min_label = request.POST.get(f'scale_min_label_{q_idx}', '').strip()
                                    scale_max_label = request.POST.get(f'scale_max_label_{q_idx}', '').strip()
                                elif question_type == 'rating':
                                    rating_max = request.POST.get(f'rating_max_{q_idx}')
                                    rating_icon = request.POST.get(f'rating_icon_{q_idx}')
                                
                                # Survey 생성
                                survey = Survey.objects.create(
                                    post=post,
                                    question=question_text.strip(),
                                    question_type=question_type,
                                    is_required=is_required,
                                    order=q_idx,
                                    scale_min=int(scale_min) if scale_min else None,
                                    scale_max=int(scale_max) if scale_max else None,
                                    scale_min_label=scale_min_label if scale_min_label else None,
                                    scale_max_label=scale_max_label if scale_max_label else None,
                                    rating_max=int(rating_max) if rating_max else None,
                                    rating_icon=rating_icon if rating_icon else None
                                )
                                
                                # 객관식, 체크박스, 드롭다운인 경우 옵션 저장
                                if question_type in ['multiple_choice', 'checkbox', 'dropdown']:
                                    # 옵션 개수 확인
                                    option_count = int(request.POST.get(f'option_count_{q_idx}', 0))
                                    
                                    for opt_idx in range(option_count):
                                        option_text = request.POST.get(f'option_{q_idx}_{opt_idx}')
                                        if option_text and option_text.strip():
                                            SurveyOption.objects.create(
                                                survey=survey,
                                                text=option_text.strip(),
                                                order=opt_idx
                                            )
                    
                    messages.success(request, '글이 성공적으로 등록되었습니다.')
                    return redirect('board:index')
                    
            except Exception as e:
                messages.error(request, f'오류가 발생했습니다: {str(e)}')
        else:
            # 기본 폼 검증 실패 시 에러 표시
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'오류 - {field}: {error}')
    else:
        form = PostForm()
    
    return render(request, 'board/write.html', {
        'form': form,
    })

def vote_survey(request, post_id):
    """설문조사 투표 - 모든 질문에 대한 투표를 한 번에 처리"""
    post = get_object_or_404(Post, pk=post_id)
    voter_ip = get_client_ip(request)
    
    if not post.has_survey:
        messages.error(request, '이 게시글에는 설문조사가 없습니다.')
        return redirect('board:detail', post_id=post.id)
    
    # 설문조사 기간 확인
    if not post.is_survey_active():
        status = post.get_survey_status()
        if status == 'pending':
            messages.error(request, '아직 설문이 시작되지 않았습니다.')
        elif status == 'closed':
            messages.error(request, '설문이 종료되었습니다.')
        return redirect('board:detail', post_id=post.id)
    
    # 이미 투표/응답했는지 확인
    existing_vote = SurveyVote.objects.filter(
        option__survey__post=post,
        voter_ip=voter_ip
    ).exists()
    
    existing_answer = SurveyAnswer.objects.filter(
        survey__post=post,
        voter_ip=voter_ip
    ).exists()
    
    has_existing = existing_vote or existing_answer
    
    # 재투표 불가능하고 이미 투표한 경우
    if has_existing and not post.allow_revote:
        messages.warning(request, '이미 응답하셨습니다.')
        return redirect('board:detail', post_id=post.id)
    
    if request.method == 'POST':
        try:
            with transaction.atomic():
                # 실명 투표인 경우 이름 확인
                voter_name = None
                if not post.anonymous_vote:
                    voter_name = request.POST.get('voter_name', '').strip()
                    if not voter_name:
                        messages.error(request, '투표자 이름을 입력해주세요.')
                        return redirect('board:detail', post_id=post.id)
                
                surveys = post.surveys.all()
                
                # 재투표인 경우 기존 투표/답변 삭제
                if existing_vote and post.allow_revote:
                    SurveyVote.objects.filter(
                        option__survey__post=post,
                        voter_ip=voter_ip
                    ).delete()
                    SurveyAnswer.objects.filter(
                        survey__post=post,
                        voter_ip=voter_ip
                    ).delete()
                
                # 각 질문에 대한 답변 처리
                for survey in surveys:
                    if survey.question_type == 'multiple_choice':
                        # 객관식 처리 (단일 선택)
                        selected_option = request.POST.get(f'survey_{survey.id}', '').strip()
                        
                        # 필수 응답인 경우에만 검증
                        if not selected_option:
                            if survey.is_required:
                                messages.error(request, f'"{survey.question}" 질문은 필수 응답입니다.')
                                return redirect('board:detail', post_id=post.id)
                            else:
                                # 선택 사항이므로 건너뛰기
                                continue
                        
                        # 투표 저장
                        option = SurveyOption.objects.get(pk=selected_option, survey=survey)
                        SurveyVote.objects.create(
                            option=option,
                            voter_ip=voter_ip,
                            voter_name=voter_name
                        )
                    
                    elif survey.question_type == 'checkbox':
                        # 체크박스 처리 (복수 선택)
                        selected_options = request.POST.getlist(f'survey_{survey.id}')
                        
                        # 필수 응답인 경우에만 검증
                        if not selected_options:
                            if survey.is_required:
                                messages.error(request, f'"{survey.question}" 질문은 필수 응답입니다.')
                                return redirect('board:detail', post_id=post.id)
                            else:
                                # 선택 사항이므로 건너뛰기
                                continue
                        
                        # 투표 저장
                        for option_id in selected_options:
                            option = SurveyOption.objects.get(pk=option_id, survey=survey)
                            SurveyVote.objects.create(
                                option=option,
                                voter_ip=voter_ip,
                                voter_name=voter_name
                            )
                    
                    elif survey.question_type == 'dropdown':
                        # 드롭다운 처리 (단일 선택)
                        selected_option = request.POST.get(f'survey_{survey.id}', '').strip()
                        
                        # 필수 응답인 경우에만 검증
                        if not selected_option:
                            if survey.is_required:
                                messages.error(request, f'"{survey.question}" 질문은 필수 응답입니다.')
                                return redirect('board:detail', post_id=post.id)
                            else:
                                # 선택 사항이므로 건너뛰기
                                continue
                        
                        # 투표 저장
                        option = SurveyOption.objects.get(pk=selected_option, survey=survey)
                        SurveyVote.objects.create(
                            option=option,
                            voter_ip=voter_ip,
                            voter_name=voter_name
                        )
                    
                    elif survey.question_type == 'linear_scale':
                        # 선형 배율 처리
                        scale_value = request.POST.get(f'survey_{survey.id}', '').strip()
                        
                        # 필수 응답인 경우에만 검증
                        if not scale_value:
                            if survey.is_required:
                                messages.error(request, f'"{survey.question}" 질문은 필수 응답입니다.')
                                return redirect('board:detail', post_id=post.id)
                            else:
                                # 선택 사항이므로 건너뛰기
                                continue
                        
                        # SurveyAnswer에 숫자 값 저장
                        SurveyAnswer.objects.create(
                            survey=survey,
                            voter_ip=voter_ip,
                            voter_name=voter_name,
                            answer_text=scale_value
                        )
                    
                    elif survey.question_type == 'rating':
                        # 등급 처리
                        rating_value = request.POST.get(f'survey_{survey.id}', '').strip()
                        
                        # 필수 응답인 경우에만 검증
                        if not rating_value:
                            if survey.is_required:
                                messages.error(request, f'"{survey.question}" 질문은 필수 응답입니다.')
                                return redirect('board:detail', post_id=post.id)
                            else:
                                # 선택 사항이므로 건너뛰기
                                continue
                        
                        # SurveyAnswer에 등급 값 저장
                        SurveyAnswer.objects.create(
                            survey=survey,
                            voter_ip=voter_ip,
                            voter_name=voter_name,
                            answer_text=rating_value
                        )
                    
                    else:
                        # 주관식 처리 (단답형, 장문형)
                        answer_text = request.POST.get(f'survey_{survey.id}', '').strip()
                        
                        # 필수 응답인 경우에만 검증
                        if not answer_text:
                            if survey.is_required:
                                messages.error(request, f'"{survey.question}" 질문은 필수 응답입니다.')
                                return redirect('board:detail', post_id=post.id)
                            else:
                                # 선택 사항이므로 건너뛰기
                                continue
                        
                        # 답변 저장
                        SurveyAnswer.objects.create(
                            survey=survey,
                            voter_ip=voter_ip,
                            voter_name=voter_name,
                            answer_text=answer_text
                        )
                
                if has_existing and post.allow_revote:
                    messages.success(request, '응답이 수정되었습니다.')
                else:
                    messages.success(request, '응답이 완료되었습니다.')
        except Exception as e:
            messages.error(request, f'투표 중 오류가 발생했습니다: {str(e)}')
    
    return redirect('board:detail', post_id=post.id)

def edit(request, post_id):
    """게시글 수정"""
    post = get_object_or_404(Post, pk=post_id)
    
    if request.method == 'POST':
        form = PostForm(request.POST, instance=post)
        
        if form.is_valid():
            form.save()
            messages.success(request, '게시글이 수정되었습니다.')
            return redirect('board:detail', post_id=post.id)
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'오류 - {field}: {error}')
    else:
        form = PostForm(instance=post)
    
    return render(request, 'board/edit.html', {
        'form': form,
        'post': post,
    })

def delete_post(request, post_id):
    """게시글 삭제"""
    post = get_object_or_404(Post, pk=post_id)
    
    if request.method == 'POST':
        try:
            post.delete()
            messages.success(request, '게시글이 삭제되었습니다.')
        except Exception as e:
            messages.error(request, f'삭제 중 오류가 발생했습니다: {str(e)}')
    else:
        messages.error(request, '잘못된 요청입니다.')
    
    return redirect('board:index')
