from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import Role, ModulePermission, CustomUser


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ['id', 'name', 'display_name', 'description', 'hierarchy_level']
        read_only_fields = ['id']

    def validate_name(self, value):
        if not value.islower() or ' ' in value:
            raise serializers.ValidationError("Name must be a lowercase code without spaces (e.g. 'custom_role').")
        if Role.objects.filter(name=value).exists():
            raise serializers.ValidationError("A role with this name already exists.")
        return value

    def validate_hierarchy_level(self, value):
        if value < 1:
            raise serializers.ValidationError("Hierarchy level must be a positive integer.")
        return value


class ModulePermissionSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='role.display_name', read_only=True)
    institution_name = serializers.CharField(source='institution.short_name', read_only=True)
    
    class Meta:
        model = ModulePermission
        fields = [
            'id', 'role', 'role_name', 'institution', 'institution_name', 'module',
            'can_create', 'can_view', 'can_update', 'can_delete', 'can_approve', 'can_export'
        ]
        read_only_fields = ['id']


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password_confirm = serializers.CharField(write_only=True, required=False, allow_blank=True, style={'input_type': 'password'})
    role_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = CustomUser
        fields = [
            'email', 'username', 'first_name', 'last_name', 'role_id',
            'phone', 'password', 'password_confirm'
        ]

    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value

    def validate(self, attrs):
        from institution.models import set_allow_all

        password = attrs.get('password')
        password_confirm = attrs.get('password_confirm')
        if password and password_confirm and password != password_confirm:
            raise serializers.ValidationError({"password_confirm": "Password fields didn't match."})

        # Check if email already exists
        email = attrs.get('email')
        if email:
            set_allow_all(True)
            if CustomUser.objects.filter(email__iexact=email).exists():
                raise serializers.ValidationError({"email": "A user with this email already exists."})

        # Check if username already exists
        username = attrs.get('username')
        if username:
            set_allow_all(True)
            if CustomUser.objects.filter(username__iexact=username).exists():
                raise serializers.ValidationError({"username": "A user with this username already exists."})

        return attrs

    def validate_role_id(self, value):
        if not Role.objects.filter(id=value).exists():
            raise serializers.ValidationError("Invalid role ID.")
        return value

    def save(self, **kwargs):
        # Extract institution from kwargs before DRF processes them
        institution = kwargs.pop('institution', None)
        # Store it for create() to use
        self._institution = institution
        return super().save(**kwargs)

    def create(self, validated_data, **kwargs):
        validated_data.pop('password_confirm', None)
        role_id = validated_data.pop('role_id')
        role = Role.objects.get(id=role_id)

        # Use institution from self._institution (set in save())
        institution = getattr(self, '_institution', None)

        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            username=validated_data['username'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=role,
            password=validated_data['password'],
            phone=validated_data.get('phone', ''),
            institution=institution
        )
        return user


class UserListSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='role.display_name', read_only=True)
    role_hierarchy = serializers.IntegerField(source='role.hierarchy_level', read_only=True)
    institution_name = serializers.CharField(source='institution.short_name', read_only=True, default=None)
    student_profile = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = [
            'id', 'email', 'username', 'first_name', 'last_name', 'role_name',
            'role_hierarchy', 'institution_name', 'phone', 'profile_picture', 'is_active', 'is_staff',
            'is_verified', 'created_at', 'updated_at', 'student_profile'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_student_profile(self, obj):
        if hasattr(obj, 'student_profile') and obj.student_profile:
            return {
                'id': obj.student_profile.id,
                'student_id': obj.student_profile.student_id,
                'roll_number': obj.student_profile.roll_number,
                'academic_year': obj.student_profile.academic_year.id if obj.student_profile.academic_year else None,
                'program': obj.student_profile.program.id if obj.student_profile.program else None,
                'current_year': obj.student_profile.current_year.id if obj.student_profile.current_year else None,
                'current_section': obj.student_profile.current_section.id if obj.student_profile.current_section else None,
            }
        return None


class UserDetailSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    role_id = serializers.IntegerField(write_only=True)
    student_profile = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = [
            'id', 'email', 'username', 'first_name', 'last_name', 'role', 'role_id',
            'phone', 'profile_picture', 'is_active', 'is_staff', 'is_verified',
            'created_at', 'updated_at', 'student_profile'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_student_profile(self, obj):
        if hasattr(obj, 'student_profile') and obj.student_profile:
            return {
                'id': obj.student_profile.id,
                'student_id': obj.student_profile.student_id,
                'roll_number': obj.student_profile.roll_number,
                'academic_year': obj.student_profile.academic_year.id if obj.student_profile.academic_year else None,
                'program': obj.student_profile.program.id if obj.student_profile.program else None,
                'current_year': obj.student_profile.current_year.id if obj.student_profile.current_year else None,
                'current_section': obj.student_profile.current_section.id if obj.student_profile.current_section else None,
            }
        return None


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'phone', 'profile_picture', 'is_active']

    def validate_phone(self, value):
        """Allow empty phone or validate format, with clear error message"""
        if not value or value.strip() == '':
            return ''
        # If provided, the model's RegexValidator will handle format validation
        return value

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, style={'input_type': 'password'})
    new_password = serializers.CharField(required=True, style={'input_type': 'password'})
    new_password_confirm = serializers.CharField(required=True, style={'input_type': 'password'})
    
    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value
    
    def validate_new_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({"new_password_confirm": "Password fields didn't match."})
        return attrs
    
    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.save()
        return user


class FacultyHODCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for Principals to create Faculty and HOD user accounts.
    Includes password field and restricts role creation to faculty/hod only.
    """
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password_confirm = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    role_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = CustomUser
        fields = [
            'email', 'username', 'first_name', 'last_name', 'role_id',
            'phone', 'password', 'password_confirm'
        ]

    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value

    def validate(self, attrs):
        from institution.models import set_allow_all

        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password_confirm": "Password fields didn't match."})

        # Check if email already exists
        email = attrs.get('email')
        if email:
            set_allow_all(True)
            if CustomUser.objects.filter(email__iexact=email).exists():
                raise serializers.ValidationError({"email": "A user with this email already exists."})

        # Check if username already exists
        username = attrs.get('username')
        if username:
            set_allow_all(True)
            if CustomUser.objects.filter(username__iexact=username).exists():
                raise serializers.ValidationError({"username": "A user with this username already exists."})

        return attrs

    def validate_role_id(self, value):
        """
        Validate that the role is a staff role (not super_admin, hr_manager, principal, or student).
        Staff roles can create other staff accounts.
        """
        try:
            role = Role.objects.get(id=value)
            # Exclude high-level roles and student role
            if role.name in ['super_admin', 'hr_manager', 'principal', 'student']:
                raise serializers.ValidationError(
                    f"Cannot create {role.display_name or role.name} accounts through this form."
                )
        except Role.DoesNotExist:
            raise serializers.ValidationError("Invalid role ID.")
        return value

    def save(self, **kwargs):
        # Extract institution from kwargs before DRF processes them
        institution = kwargs.pop('institution', None)
        # Store it for create() to use
        self._institution = institution
        return super().save(**kwargs)

    def create(self, validated_data, **kwargs):
        validated_data.pop('password_confirm')
        role_id = validated_data.pop('role_id')
        role = Role.objects.get(id=role_id)

        # Use institution from self._institution (set in save())
        institution = getattr(self, '_institution', None)

        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            username=validated_data['username'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=role,
            password=validated_data['password'],
            phone=validated_data.get('phone', ''),
            institution=institution
        )
        return user


class HRUserCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for HR Managers to create Faculty, Admin Staff, and Accountant user accounts.
    Includes password field and restricts role creation to faculty/admin_staff/accountant.
    """
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password_confirm = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    role_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = CustomUser
        fields = [
            'email', 'username', 'first_name', 'last_name', 'role_id',
            'phone', 'password', 'password_confirm'
        ]

    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value

    def validate(self, attrs):
        from institution.models import set_allow_all

        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password_confirm": "Password fields didn't match."})

        # Check if email already exists
        email = attrs.get('email')
        if email:
            set_allow_all(True)
            if CustomUser.objects.filter(email__iexact=email).exists():
                raise serializers.ValidationError({"email": "A user with this email already exists."})

        # Check if username already exists
        username = attrs.get('username')
        if username:
            set_allow_all(True)
            if CustomUser.objects.filter(username__iexact=username).exists():
                raise serializers.ValidationError({"username": "A user with this username already exists."})

        return attrs

    def validate_role_id(self, value):
        """
        Validate that the role is a staff role (not super_admin, hr_manager, principal, or student).
        HR Managers can create staff accounts but not high-level admin roles.
        """
        try:
            role = Role.objects.get(id=value)
            # Exclude high-level roles and student role
            if role.name in ['super_admin', 'hr_manager', 'principal', 'student']:
                raise serializers.ValidationError(
                    f"Cannot create {role.display_name or role.name} accounts through this form."
                )
        except Role.DoesNotExist:
            raise serializers.ValidationError("Invalid role ID.")
        return value

    def save(self, **kwargs):
        # Extract institution from kwargs before DRF processes them
        institution = kwargs.pop('institution', None)
        # Store it for create() to use
        self._institution = institution
        return super().save(**kwargs)

    def create(self, validated_data, **kwargs):
        validated_data.pop('password_confirm')
        role_id = validated_data.pop('role_id')
        role = Role.objects.get(id=role_id)

        # Use institution from self._institution (set in save())
        institution = getattr(self, '_institution', None)

        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            username=validated_data['username'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=role,
            password=validated_data['password'],
            phone=validated_data.get('phone', ''),
            institution=institution
        )
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, style={'input_type': 'password'})

    def validate(self, attrs):
        email = attrs.get('email')
        password = attrs.get('password')

        if email and password:
            from accounts.models import CustomUser
            from institution.models import set_allow_all, clear_institution

            # Temporarily bypass institution filter for login
            set_allow_all(True)
            try:
                try:
                    user = CustomUser.objects.get(email=email)
                except CustomUser.DoesNotExist:
                    raise serializers.ValidationError("Invalid email or password.")

                if not user.check_password(password):
                    raise serializers.ValidationError("Invalid email or password.")

                if not user.is_active:
                    raise serializers.ValidationError("User account is disabled.")

                attrs['user'] = user
            finally:
                # Reset the institution context
                clear_institution()
        else:
            raise serializers.ValidationError("Must include email and password.")

        return attrs
