package es.udc.bjjapp.backend.rest.dtos;

import es.udc.bjjapp.backend.model.entities.User;

public class UserConversor {

	private UserConversor() {
	}

	public static final UserDto toUserDto(User user) {
		return new UserDto(user.getId(), user.getUserName(), user.getFirstName(), user.getLastName(), user.getEmail(),
				user.getRole().toString(), user.getBelt().toString());
	}

	public static final User toUser(UserDto userDto) {
		User.BeltType belt = User.BeltType.WHITE;
		if (userDto.getBelt() != null) {
			try {
				belt = User.BeltType.valueOf(userDto.getBelt().toUpperCase());
			} catch (IllegalArgumentException e) {
				belt = User.BeltType.WHITE;
			}
		}
		return new User(userDto.getUserName(), userDto.getPassword(), userDto.getFirstName(), userDto.getLastName(),
				userDto.getEmail(), belt);
	}

	public static final AuthenticatedUserDto toAuthenticatedUserDto(String serviceToken, User user) {

		return new AuthenticatedUserDto(serviceToken, toUserDto(user));

	}

}
