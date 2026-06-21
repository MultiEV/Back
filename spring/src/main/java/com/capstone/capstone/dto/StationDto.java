package com.capstone.capstone.dto;

import lombok.Getter;
import lombok.Setter;

@Getter
@Setter
public class StationDto {

    private Long stationId;
    private CurrentStateDto currentState;
    private ConstraintsDto constraints;
}