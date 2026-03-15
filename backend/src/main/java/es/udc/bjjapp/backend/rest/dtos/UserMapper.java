package es.udc.bjjapp.backend.rest.dtos;

import org.mapstruct.Mapper;
import org.mapstruct.Mapping;

import es.udc.bjjapp.backend.model.entities.User;

@Mapper(componentModel = "spring")
public interface UserMapper {

    @Mapping(target = "role", expression = "java(user.getRole().toString())")
    @Mapping(target = "password", ignore = true)
    UserDto toUserDto(User user);

    @Mapping(target = "password", ignore = true)
    @Mapping(target = "role", ignore = true)
    @Mapping(target = "id", ignore = true)
    User toUser(UserDto userDto);

    default AuthenticatedUserDto toAuthenticatedUserDto(String serviceToken, User user) {
        return new AuthenticatedUserDto(serviceToken, toUserDto(user));
    }

}
