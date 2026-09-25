from rest_framework import serializers
from .models import Result, GradeCard, StudentPromotion
from student.models import Student

class ResultListSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)

    class Meta:
        model = Result
        fields = [
            'id', 'student', 'student_id', 'student_name', 'course_subject', 'subject_code',
            'subject_name', 'internal_marks', 'external_marks', 'total_marks', 'max_marks',
            'grade', 'percentage', 'is_pass', 'status'
        ]
        read_only_fields = ['institution']

class ResultDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Result
        fields = '__all__'
        read_only_fields = ['institution']

class GradeCardListSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    year_name = serializers.CharField(source='course_year.name', read_only=True)
    student_details = serializers.SerializerMethodField()
    results = serializers.SerializerMethodField()
    program_name = serializers.CharField(source='course_year.program.name', read_only=True)
    program_short_name = serializers.CharField(source='course_year.program.short_name', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)
    generated_date = serializers.DateTimeField(source='generated_at', read_only=True)

    class Meta:
        model = GradeCard
        fields = [
            'id', 'student', 'student_id', 'student_name', 'student_details', 'course_year',
            'year_name', 'academic_year', 'academic_year_name', 'total_marks', 'max_marks',
            'percentage', 'overall_grade', 'result_status', 'is_published', 'results',
            'program_name', 'program_short_name', 'generated_date'
        ]
        read_only_fields = ['institution']

    def get_student_details(self, obj):
        student = obj.student
        return {
            'student_id': student.student_id,
            'roll_number': student.roll_number,
            'first_name': student.user.first_name,
            'last_name': student.user.last_name,
            'program_name': obj.course_year.program.name if obj.course_year and obj.course_year.program else '',
            'program_short_name': obj.course_year.program.short_name if obj.course_year and obj.course_year.program else ''
        }

    def get_results(self, obj):
        from .models import Result
        # Accept both published and processed results for flexibility
        results = Result.objects.filter(
            student=obj.student,
            exam_schedule__course_year=obj.course_year,
            status__in=['published', 'processed']
        )
        return ResultListSerializer(results, many=True).data

class GradeCardDetailSerializer(serializers.ModelSerializer):
    results = ResultListSerializer(many=True, read_only=True)
    
    class Meta:
        model = GradeCard
        fields = '__all__'
        read_only_fields = ['institution']

class StudentPromotionSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    from_year_name = serializers.CharField(source='from_year.name', read_only=True)
    to_year_name = serializers.CharField(source='to_year.name', read_only=True)
    approved_by_name = serializers.SerializerMethodField()

    def get_approved_by_name(self, obj):
        if obj.approved_by:
            return obj.approved_by.get_full_name()
        return None

    class Meta:
        model = StudentPromotion
        fields = '__all__'
        read_only_fields = ['institution']

class StudentPromotionBulkCreateSerializer(serializers.Serializer):
    year_students = serializers.ListField(
        child=serializers.JSONField()
    )

class StudentPerformanceResponseSerializer(serializers.Serializer):
    student_id = serializers.CharField()
    student_name = serializers.CharField()
    current_percentage = serializers.FloatField()
    total_marks_obtained = serializers.DecimalField(max_digits=7, decimal_places=2)
    total_max_marks = serializers.DecimalField(max_digits=7, decimal_places=2)
    years_completed = serializers.IntegerField()

class StudentGradeCardSerializer(serializers.ModelSerializer):
    student_details = serializers.SerializerMethodField()
    results = serializers.SerializerMethodField()
    program_name = serializers.CharField(source='course_year.program.name', read_only=True)
    program_short_name = serializers.CharField(source='course_year.program.short_name', read_only=True)
    year_name = serializers.CharField(source='course_year.name', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)
    generated_date = serializers.DateTimeField(source='generated_at', read_only=True)

    class Meta:
        model = GradeCard
        fields = [
            'id', 'student', 'student_details', 'course_year', 'program_name',
            'program_short_name',
            'year_name', 'academic_year', 'academic_year_name', 'total_marks',
            'max_marks', 'percentage', 'overall_grade', 'result_status',
            'is_published', 'results', 'generated_date'
        ]

    def get_student_details(self, obj):
        student = obj.student
        return {
            'student_id': student.student_id,
            'roll_number': student.roll_number,
            'first_name': student.user.first_name,
            'last_name': student.user.last_name,
            'program_name': obj.course_year.program.name if obj.course_year else '',
            'program_short_name': obj.course_year.program.short_name if obj.course_year and obj.course_year.program else ''
        }

    def get_results(self, obj):
        from .models import Result
        # Accept both published and processed results for flexibility
        results = Result.objects.filter(
            student=obj.student,
            exam_schedule__course_year=obj.course_year,
            status__in=['published', 'processed']
        )
        return ResultListSerializer(results, many=True).data
